import json, urllib.request, urllib.error, sys, math
BASE="http://127.0.0.1:8000/api/v1"
def call(method, path, body=None, role=None, actor=None):
    url=BASE+path
    data=json.dumps(body).encode() if body is not None else None
    req=urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type","application/json")
    if role is not None: req.add_header("X-Demo-Role", role)
    if actor is not None: req.add_header("X-Demo-Actor", actor)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            txt=r.read().decode()
            return r.status, (json.loads(txt) if txt else None)
    except urllib.error.HTTPError as e:
        txt=e.read().decode()
        try: j=json.loads(txt)
        except Exception: j=txt
        return e.code, j

results=[]
def check(name, cond, detail=""):
    results.append((name, "PASS" if cond else "FAIL", detail))
    print(("PASS " if cond else "FAIL ")+name+(" :: "+str(detail) if not cond else ""))

s,_=call("POST","/demo/reset",role="admin",actor="qa")
check("reset admin works", s==200, s)
s,b=call("POST","/scheduler/approve",{"task_id":"nope"})
check("approve unauthenticated rejected (403)", s==403, (s,b))
s,b=call("POST","/scheduler/override",{"task_id":"nope","reason":"x"})
check("override unauthenticated rejected (403)", s==403, (s,b))
s,b=call("POST","/demo/reset")
check("reset unauthenticated rejected (403)", s==403, (s,b))
s,b=call("POST","/scheduler/run",{"strategy":"dynamic_slack"},role="coordinator")
check("scheduler run 200", s==200, (s,b))
tasks=b.get("tasks",[]) if isinstance(b,dict) else []
check("scheduler produced recommended tasks", len(tasks)>0 and all(t["status"]=="recommended" for t in tasks), len(tasks))
tid=tasks[0]["task_id"] if tasks else None
for role in ["resident","responder"]:
    s,b=call("POST","/scheduler/approve",{"task_id":tid},role=role)
    check("approve as %s -> 403"%role, s==403, (s,b))
s,b=call("POST","/tasks/%s/accept"%tid,{"notes":""},role="responder")
check("responder cannot accept recommended task", s==403, (s,b))
s,b=call("POST","/scheduler/approve",{"task_id":tid,"reason":"qa"},role="coordinator")
check("approve as coordinator -> 200 approved", s==200 and isinstance(b,dict) and b.get("status")=="approved", (s,b))
s,b=call("POST","/scheduler/approve",{"task_id":tid,"reason":"qa"},role="coordinator")
check("approve already approved -> 200 idempotent", s==200, (s,b))
s,b=call("POST","/scheduler/run",{"strategy":"dynamic_slack"},role="coordinator")
s,q=call("GET","/scheduler/queue?limit=300")
cancelled=None
for row in q.get("items",[]):
    if row.get("task") and row["task"]["status"]=="cancelled":
        cancelled=row["task"]["task_id"]; break
if cancelled:
    s,b=call("POST","/scheduler/approve",{"task_id":cancelled,"reason":"qa"},role="coordinator")
    check("approving cancelled task rejected", s in (400,403,409), (s,b))
else:
    print("NOTE no cancelled task on queue to test approve-cancelled")

s,b=call("POST","/tasks/%s/accept"%tid,{"notes":"on my way"},role="responder")
check("responder accept approved task", s==200 and b.get("status")=="accepted", (s,b))
s,b=call("POST","/tasks/%s/arrive"%tid,{"notes":"at door"},role="responder")
check("responder arrive", s==200 and b.get("status")=="arrived", (s,b))
s,b=call("POST","/tasks/%s/complete"%tid,{"notes":"done"},role="responder")
check("responder complete", s==200 and b.get("status")=="completed", (s,b))
s,b=call("POST","/tasks/%s/accept"%tid,{"notes":"reopen?"},role="responder")
check("completed task cannot return to accepted", s in (400,403,409), (s,b))
s,b=call("POST","/tasks/%s/complete"%tid,{"notes":"again"},role="responder")
check("completed task cannot complete again", s in (400,403,409), (s,b))

s,b=call("GET","/households")
items=b.get("items",[])
hh_no_consent=[i["household"] for i in items if not i["household"].get("consent")][:1]
hh_with=[i["household"] for i in items if i["household"].get("consent") and i["household"]["consent"].get("revoked_at") is None][:1]
print("hh no consent:", hh_no_consent[0]["household_id"] if hh_no_consent else None, "with consent:", hh_with[0]["household_id"] if hh_with else None)
if hh_no_consent:
    hid=hh_no_consent[0]["household_id"]
    s,b=call("POST","/check-ins",{"household_id":hid,"status":"need_assistance","message":"room is cold"},role="resident")
    check("check-in on household without consent handled", s in (200,403), (s,b))
    if s==200:
        check("check-in records consent_verified false", b["checkin"]["consent_verified"] is False, b["checkin"]["consent_verified"])
if hh_with:
    hid=hh_with[0]["household_id"]
    s,b=call("POST","/check-ins",{"household_id":hid,"status":"safe"},role="resident")
    check("safe check-in 200", s==200, (s,b))
    check("safe check-in consent_verified true", b["checkin"]["consent_verified"] is True, b["checkin"].get("consent_verified"))
    s,b=call("GET","/households/%s"%hid)
    check("check-in history has entry", len(b.get("checkins",[]))>=1, len(b.get("checkins",[])))
s,b=call("POST","/check-ins",{"household_id":"NOPE","status":"safe"},role="resident")
check("check-in unknown household -> 404", s==404, (s,b))
s,b=call("POST","/check-ins",{"household_id":"HH-0001","status":"bogus"},role="resident")
check("check-in invalid status -> 422", s==422, s)

s,b=call("POST","/predictions/thermal",{"indoor_temp_c":20,"outdoor_temp_c":-10,"tau_hours":10,"danger_temp_c":12,"power_available":False,"heating_available":False})
exp=round(10*math.log((20+10)/(12+10))*60,1)
check("thermal formula matches", s==200 and abs((b.get("time_to_threshold_min") or -1)-exp)<=0.1, (s,b.get("time_to_threshold_min") if isinstance(b,dict) else b, exp))
s,b=call("POST","/predictions/thermal",{"indoor_temp_c":None,"outdoor_temp_c":-10,"tau_hours":10})
check("thermal missing -> insufficient_data", s==200 and b["status"]=="insufficient_data" and b["time_to_threshold_min"] is None, (s,b.get("status")))
s,b=call("POST","/predictions/thermal",{"indoor_temp_c":20,"outdoor_temp_c":-10,"tau_hours":-5})
check("thermal negative tau -> insufficient_data or 422", s in (200,422) and (s==422 or b["status"]=="insufficient_data"), (s,b.get("status") if isinstance(b,dict) else b))
s,b=call("POST","/predictions/thermal",{"indoor_temp_c":20,"outdoor_temp_c":15,"tau_hours":10})
check("thermal unreachable handled", s==200 and b["status"]=="unreachable_under_model" and b["time_to_threshold_min"] is None, (s,b.get("status")))

s,b=call("POST","/predictions/battery",{"capacity_wh":500,"health_factor":0.8,"current_soc":0.6,"power_watts":100,"safety_reserve_pct":0.1})
check("battery formula matches (120 min)", s==200 and abs(b["runtime_min"]-120)<=0.1, (s,b.get("runtime_min")))
s,b=call("POST","/predictions/battery",{"capacity_wh":-500,"health_factor":0.8,"current_soc":0.6,"power_watts":100})
check("battery negative capacity rejected/handled", s==422 or (s==200 and (b["runtime_min"] is None or b["runtime_min"]>=0)), (s, b if s!=200 else {"status":b.get("status"),"runtime_min":b.get("runtime_min")}))
s,b=call("POST","/predictions/battery",{"capacity_wh":500,"health_factor":-0.8,"current_soc":0.6,"power_watts":100})
check("battery negative health rejected/handled", s==422 or (s==200 and (b["runtime_min"] is None or b["runtime_min"]>=0)), (s, b if s!=200 else {"status":b.get("status"),"runtime_min":b.get("runtime_min")}))
s,b=call("POST","/predictions/battery",{"capacity_wh":500,"health_factor":1.5,"current_soc":0.6,"power_watts":100})
check("battery health>1 rejected/handled", s==422 or (s==200 and (b["runtime_min"] is None or b["runtime_min"]>=0)), (s, b if s!=200 else {"status":b.get("status"),"runtime_min":b.get("runtime_min")}))
s,b=call("POST","/predictions/battery",{"capacity_wh":500,"health_factor":0.8,"current_soc":1.5,"power_watts":100})
check("battery soc>1 rejected/handled", s==422 or (s==200 and (b["runtime_min"] is None or b["runtime_min"]>=0)), (s, b if s!=200 else {"status":b.get("status"),"runtime_min":b.get("runtime_min")}))
s,b=call("POST","/predictions/battery",{"capacity_wh":500,"health_factor":0.8,"current_soc":0.6,"power_watts":0})
check("battery zero load handled", s==422 or (s==200 and b["status"]=="invalid_load" and b["runtime_min"] is None), (s,b.get("status") if isinstance(b,dict) else b))
s,b=call("POST","/predictions/battery",{"capacity_wh":None,"health_factor":0.8,"current_soc":0.6,"power_watts":100})
check("battery missing capacity -> unknown", s==200 and b["status"]=="unknown" and b["runtime_min"] is None, (s,b.get("status")))

s,b=call("GET","/households")
items=b.get("items",[])
hid=items[0]["household"]["household_id"]
s,a=call("POST","/predictions/uncertainty",{"household_id":hid,"n_samples":500,"seed":123})
s2,b2=call("POST","/predictions/uncertainty",{"household_id":hid,"n_samples":500,"seed":123})
key=lambda x:(x["t_danger_p10_min"],x["t_danger_p50_min"],x["t_danger_p90_min"])
check("uncertainty reproducible with same seed", s==200 and s2==200 and key(a)==key(b2), (key(a) if s==200 else s, key(b2) if s2==200 else s2))
s,b=call("POST","/predictions/uncertainty",{"household_id":hid,"n_samples":50})
check("uncertainty n_samples<100 -> 422", s==422, s)

payload={"display_label":"QA Test Home","service_area_id":"northpine-west","feeder_id":"feeder-west","latitude":44.962,"longitude":-93.292,"building_type":"poor_older_detached","tau_hours":7.5,"indoor_temp_c":None,"power_available":True,"heating_available":True,"devices":[],"consent":{"household_id":"pending","share_location":True,"share_device_needs":True,"share_checkins":True}}
s,hh=call("POST","/households",payload,role="resident")
check("register household 200", s==200, (s,hh))
if s==200:
    nid=hh["household_id"]
    check("consent household_id fixed to new id", hh.get("consent") and hh["consent"]["household_id"]==nid, hh.get("consent"))
    s,b=call("GET","/households/%s"%nid)
    check("new household persisted", s==200 and b["household"]["display_label"]=="QA Test Home", s)
    s,b=call("PATCH","/households/%s"%nid,{"indoor_temp_c":17.5},role="resident")
    check("patch household updates temp", s==200 and b.get("indoor_temp_c")==17.5, (s,b))
    s,b=call("PATCH","/households/%s"%nid,{"indoor_temp_c":999},role="resident")
    check("patch invalid temp rejected 422", s==422, (s,b))
    s,b=call("POST","/households/%s/consent"%nid,{"household_id":nid,"share_location":False,"revoked_at":"2026-01-01T00:00:00Z"},role="resident")
    check("consent revoked", s==200 and b["consent"]["revoked_at"] is not None, (s,b.get("consent") if isinstance(b,dict) else b))
s,b=call("POST","/households",{"display_label":"Bad"},role="resident")
check("invalid household payload -> 422", s==422, s)

s,b=call("POST","/events/simulate",{"action":"start_storm","outdoor_temp_c":-15},role="resident")
check("resident cannot start storm -> 403", s==403, (s,b))
s,b=call("POST","/events/simulate",{"action":"start_storm","outdoor_temp_c":-15},role="coordinator")
check("start storm 200", s==200 and b["summary"]["storm_active"] is True, (s,b if s!=200 else b["summary"].get("storm_active")))
s,b=call("POST","/events/simulate",{"action":"trigger_outage","feeder_ids":["feeder-west"]},role="coordinator")
check("trigger outage 200", s==200 and "feeder-west" in b["summary"]["active_outage_feeders"], (s,b if s!=200 else b["summary"].get("active_outage_feeders")))
s,b=call("GET","/households?service_area_id=northpine-west")
check("households area filter works", s==200 and all(i["household"]["service_area_id"]=="northpine-west" for i in b["items"]) and len(b["items"])>0, len(b.get("items",[])))
s,b=call("POST","/events/simulate",{"action":"advance","minutes":60},role="coordinator")
check("advance storm 200", s==200 and b["state"]["storm_elapsed_min"]==60, (s,b))
s,b=call("POST","/events/simulate",{"action":"restore_outage","feeder_ids":["feeder-west"]},role="coordinator")
check("restore outage 200", s==200 and "feeder-west" not in b["summary"]["active_outage_feeders"], (s,b))
s,b=call("POST","/events/simulate",{"action":"bogus"},role="coordinator")
check("unknown simulate action rejected 400", s==400, s)

s,b=call("POST","/simulations/latest/compare")
check("compare 3 strategies", s==200 and len(b.get("comparison",[]))==3, (s,len(b.get("comparison",[])) if isinstance(b,dict) else b))
if s==200:
    for m in b["comparison"]:
        check("metrics sane %s"%m["strategy"], m["total_households_evaluated"]==300 and m["assigned_count"]+m["unserved_count"]==m["households_requiring_action"], (m["assigned_count"],m["unserved_count"],m["households_requiring_action"]))
s,b=call("POST","/simulations/latest/replay")
print("INFO replay latest ->", s)

s,b=call("GET","/households/NOPE")
check("missing household 404", s==404, s)
s,b=call("GET","/scheduler/explain/NOPE")
check("missing explain 404", s==404, s)
s,b=call("POST","/check-ins/parse",{"message":""})
check("parse empty returns unknown", s==200 and b.get("reported_status")=="unknown", (s,b.get("reported_status") if isinstance(b,dict) else b))

fails=[r for r in results if r[1]=="FAIL"]
print("\nSUMMARY total=%d pass=%d fail=%d"%(len(results),len(results)-len(fails),len(fails)))
for f in fails: print("FAILED:",f[0],f[2])
