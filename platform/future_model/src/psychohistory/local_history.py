"""CG12 uses the existing authenticated DecisionRecords entity stream and backup."""
from datetime import UTC, datetime
import hmac
import json
from .decision_records import _signature, canonical
from .local_schedule import Plan, solve

REF = "local:decisions/1"  # ':' is outside legacy client identifiers


def read_log(store, db, key, write=False):
    head = store._entity_head(db)
    row = None
    if store._content(db,write=write,create=write) and db.execute(
        "SELECT 1 FROM personal.sqlite_master WHERE name='entity_log'"
    ).fetchone():
        row = db.execute("SELECT payload FROM personal.entity_log WHERE id=1").fetchone()
    if bool(row)!=bool(head) or row and not hmac.compare_digest(head[0],_signature(row[0],key)):
        raise ValueError("记录缺失或不一致，请先复验最新备份")
    return json.loads(row[0]) if row else []


def publish(db, key, events):
    raw = canonical(events)
    if len(events)>1000 or len(raw.encode())>4_000_000:
        raise ValueError("记录达到上限，请先导出")
    db.execute("CREATE TABLE IF NOT EXISTS main.entity_head (id INTEGER PRIMARY KEY, signature TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS personal.entity_log (id INTEGER PRIMARY KEY, payload TEXT)")
    db.execute("INSERT OR REPLACE INTO personal.entity_log VALUES(1,?)",(raw,))
    db.execute("INSERT OR REPLACE INTO main.entity_head VALUES(1,?)",(_signature(raw,key),))


ENGINE = "cg13/1"


def net_paid(view,name):
    return view["actual"][name]["cash"] - sum(
        r["cash"] for r in view.get("refunds",{}).values() if r["name"]==name and r["settled"])


def residual(view, proposal):
    """Lock paid slots to the signed witness, replacing forecast costs only in the solver."""
    saved = view["saved"] or {}
    if (view["held"] or not view["actual"] or not saved.get("schedule")
            or saved.get("engine") != ENGINE or not proposal.get("plan")
            or saved["as_of"] != proposal["as_of"]):
        raise ValueError("需核对同日原计划、实付及余项释放")
    plan = Plan(**proposal["plan"])
    prior = Plan(**saved["plan"])
    jobs = {j.name:j for j in plan.jobs}
    paid = view["actual"]
    if (plan.windows != prior.windows or plan.currency != prior.currency
            or not {j.name for j in prior.jobs} <= jobs.keys() or jobs.keys() == paid.keys()):
        raise ValueError("账户、日期和原有任务须保持完整")
    fixed = {r["name"]:r for r in saved["schedule"] if r["name"] in paid}
    for j in prior.jobs:
        if j.name in paid:
            if jobs[j.name] != j or j.name not in fixed:
                raise ValueError("已执行项目不可移动或改价，请单独更正实付")
            jobs[j.name].cash = net_paid(view,j.name)
    result = solve(plan, fixed=fixed)
    result["plan"] = proposal["plan"]
    left = []
    for w in plan.windows:
        for a, cap in w.funds.items():
            used = sum(jobs[r["name"]].cash for r in result["schedule"]
                       if r["day"] == w.day and jobs[r["name"]].account == a)
            if result["schedule"]:
                left.append(dict(day=w.day,account=a,remaining=cap-w.held.get(a,0)-used))
    result["residual"] = dict(fixed=fixed, paid=paid, left=left, events=view["payments"],
                              refunds=view.get("refunds",{}),
                              remaining=[n for n in jobs if n not in paid])
    return result


def project(events):
    view = dict(saved=None,held=False,actual={},payments={},refunds={},feedback={},history=[])
    for event in events:
        if event["ref"]!=REF or event["operation"]=="redacted":
            continue
        action, value = event["operation"],event["value"]
        if action=="save":
            view["saved"] = value if value.get("engine")==ENGINE else {
                **value, "status":"NEEDS_REVIEW", "original_status":value["status"]}
        elif action in ("reserve","release"):
            view["held"] = action=="reserve"
        elif action in ("report","correct"):
            view["actual"][value["name"]] = value
            view["payments"][value["name"]] = event["revision"]
        elif action in ("refund","settle"):
            view["refunds"][value["event_id"]] = value
            view["payments"][value["name"]] = event["revision"]
        elif action=="feedback":
            view["feedback"][value["name"]] = value
        elif action=="withdraw":
            view["feedback"].pop(value["name"],None)
        view["history"].append(dict(action=action,at=event["known"],version=event["revision"],value=value))
    if view["saved"] and view["saved"].get("residual"):
        # Keep forecast and current balances distinct after corrections.
        view["stale"] = view["saved"]["residual"]["events"]!=view["payments"]
    view["balances"] = []
    if view["held"] or view["actual"]:
        saved = view["saved"]
        plan = Plan(**saved["plan"])
        slots = {r["name"]:r["day"] for r in saved["schedule"]}
        for w in plan.windows:
            for account,money in w.funds.items():
                remaining = money-w.held.get(account,0)
                for j in plan.jobs:
                    if slots[j.name]==w.day and j.account==account:
                        if j.name in view["actual"]:
                            remaining -= net_paid(view,j.name)
                        elif view["held"]:
                            remaining -= j.cash
                view["balances"].append(dict(day=w.day,account=account,remaining=remaining))
    return view


def check_action(view, action, value):
    saved = view["saved"] or {}
    held,actual = view["held"],view["actual"]
    name = value.get("name")
    jobs = {j["name"]:j for j in saved.get("plan",{}).get("jobs",[])}
    if action=="save":
        if (held or (view["feedback"] and not actual) or value.get("engine") != ENGINE
                or value["status"] in ("UNKNOWN","ARCHIVED","NEEDS_REVIEW") or value.get("missing")
                or value.get("question") or value.get("hypothetical")):
            raise ValueError("先核实缺项或处理原有预留、实绩和反馈")
        if actual:
            expected = residual(view,value)
            if expected["status"]!="SCHEDULED" or any(value.get(k)!=v for k,v in expected.items()):
                raise ValueError("请用当前实付重新试排余项")
        elif "plan" in value and solve(Plan(**value["plan"]))["schedule"]!=value["schedule"]:
            raise ValueError("排程已变")
    elif action=="reserve":
        if held or saved.get("status")!="SCHEDULED" or "plan" not in saved:
            raise ValueError("请先保存可执行排程")
        expected = residual(view,saved) if actual else solve(Plan(**saved["plan"]))
        if (expected["status"]!="SCHEDULED" or expected["schedule"]!=saved["schedule"]
                or expected.get("residual")!=saved.get("residual")):
            raise ValueError("仅可预留已保存且重新验证通过的联合安排")
    elif action=="release":
        if not held or len(actual)==len(jobs):
            raise ValueError("没有未执行的预留")
    elif action in ("report","correct"):
        if name not in jobs or (action=="report" and (not held or name in actual)) or (
            action=="correct" and name not in actual):
            raise ValueError("只能按任务身份记录一次，已有支出请单独纠错")
        if any(p not in actual for p in jobs[name]["after"]):
            raise ValueError("前置任务尚未报告完成")
        if type(value.get("cash")) is not int or not 0<=value["cash"]<=10**10:
            raise ValueError("请明确实付金额（分）")
        if sum(r["cash"] for r in view["refunds"].values() if r["name"]==name)>value["cash"]:
            raise ValueError("更正后原支付不足以覆盖累计退款")
    elif action in ("refund","settle"):
        key = value.get("event_id")
        if (name not in actual or not key or not key.strip() or type(value.get("cash")) is not int
                or value["cash"]<=0 or type(value.get("settled")) is not bool):
            raise ValueError("请明确原支付、退款编号、正金额及到账状态")
        old = view["refunds"].get(key)
        if action=="settle":
            if not old or old["settled"] or value!={**old,"settled":True}:
                raise ValueError("仅可确认同一笔待收退款到账")
        elif old or value["cash"]+sum(r["cash"] for r in view["refunds"].values()
                                     if r["name"]==name)>actual[name]["cash"]:
            raise ValueError("退款编号重复或累计超出原实付")
    elif action=="feedback":
        if name not in actual and not (name=="原计划" and saved.get("status")=="REVIEW"):
            raise ValueError("缺少原始计划或实际报告")
        if type(value.get("minutes")) is not int or not 0<=value["minutes"]<=525600:
            raise ValueError("请明确实际分钟数")
    elif action=="withdraw":
        if name not in view["feedback"]:
            raise ValueError("无有效反馈")
    elif action=="delete":
        if held and len(actual)<len(jobs):
            raise ValueError("请单独释放剩余预留后再删除")
    else:
        raise ValueError("未授权操作")


def append(store, epoch, version, action, value, receipt):
    with store._authorized(epoch,write=True) as (db,key):
        events = read_log(store,db,key,True)
        if any(e.get("receipt")==receipt for e in events):
            return
        if len(events)!=version:
            raise ValueError("记录已改变，请重新打开")
        check_action(project(events),action,value)
        if action=="reserve" and store._has_cash_reservations(db) and db.execute(
                "SELECT 1 FROM main.cash_reservations WHERE released=0").fetchone():
            raise ValueError("旧工作台仍有未释放的预留，无法确认是否重复")
        if action=="delete":
            for e in events:
                if e["ref"]==REF:
                    e.update(operation="redacted",value=None)
        now = datetime.now(UTC).isoformat()
        events.append(dict(operation=action,ref=REF,value=value,revision=version+1,kind="decision",
                           recorded=now,known=now,occurred=now,confirmed=now,receipt=receipt))
        publish(db,key,events)
        if canonical(read_log(store,db,key,True))!=canonical(events):
            raise ValueError("回读不一致")
