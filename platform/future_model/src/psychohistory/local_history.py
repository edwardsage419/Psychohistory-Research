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


def project(events):
    view = dict(saved=None,held=False,actual={},feedback={},history=[])
    for event in events:
        if event["ref"]!=REF or event["operation"]=="redacted":
            continue
        action, value = event["operation"],event["value"]
        if action=="save":
            view["saved"] = value
        elif action in ("reserve","release"):
            view["held"] = action=="reserve"
        elif action in ("report","correct"):
            view["actual"][value["name"]] = value
        elif action=="feedback":
            view["feedback"][value["name"]] = value
        elif action=="withdraw":
            view["feedback"].pop(value["name"],None)
        view["history"].append(dict(action=action,at=event["known"],value=value))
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
                            remaining -= view["actual"][j.name]["cash"]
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
        if held or actual or view["feedback"] or value["status"] in ("UNKNOWN","ARCHIVED") or value.get("missing"):
            raise ValueError("先核实缺项或处理原有预留、实绩和反馈")
        if "plan" in value and solve(Plan(**value["plan"]))["schedule"]!=value["schedule"]:
            raise ValueError("排程已变")
    elif action=="reserve":
        if held or actual or saved.get("status")!="SCHEDULED" or solve(Plan(**saved["plan"]))["schedule"]!=saved["schedule"]:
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
