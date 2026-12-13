"""Bounded shared-resource language. All edits remain within a trial."""
import re
from itertools import product
from hashlib import sha256

from .plan_language import UNITS, DISPLAY, readings, condition, holds
from .plan_rules import Catalog, derive, calculate
from .decision_event_projection import Event, project


def view_at(stream, session, effective, known, receipts):
    """Trial revision ticks. Never back-date knowledge to occurrence."""
    return project([e for e in stream if e.occurred <= effective and e.received <= known],
                   session=session, at=effective if effective >= known else known,
                   host_receipts=receipts)


ENTRY = re.compile(r"^联合规划[：:]")
NAME = r"[一-鿿A-Za-z0-9]{1,16}"
REL = re.compile(rf"({NAME})(又名|依赖|服务)({NAME})")
PERIOD = re.compile("本周|本月|今天|明天|下周|下月")
UNSAFE = re.compile(
    "若|除|假如|和|以及|并且|与|分别|共同|之前|之后|大概|约|超过|可能|据|说|预计|估|禁止|如果|假设|无需|"
    "不|没|或|取消|撤回|更正|实际|预算|费用|时间|耗时|依赖|服务|又名|最多|至少|每|上限|收入|通勤|难度|"
    "到账|本周|下周|本月|下月|今天|明天|不含|可加价值|编号|昨日|昨天|据称|似乎|要求|必须|低于|高于"
)


def valid(name):
    if not re.fullmatch(NAME, name) or UNSAFE.search(name) or name in ("它", "另一个"):
        raise ValueError("请核对名称或拆开条件")
    return name


def evaluate(turns, confirm, *, catalog=Catalog(), as_of=0):
    values, aliases, kinds, facts, events, errors, layers = {}, {}, {}, [], [], [], []
    codes = {}
    scores = {}
    streams = {}
    period = last = first = None
    extra = 0
    deposits = set()
    guards = []
    feedback = []
    confirmed = turns[-1].text.strip() == confirm
    for turn in turns:
        subject = None
        for part in re.split(r"[，,；;。？?\n]", ENTRY.sub("", turn.text, count=1) if turn is turns[0] else turn.text):
            part = part.strip()
            if not part or part == "一起做行吗" or part == confirm and turn.text.strip() == confirm:
                continue
            event = dict(text=part, revision=turn.revision, id=len(events), depth=len(layers),
                         occurred=turn.revision)
            events.append(event)
            try:
                if len(events) > 48:
                    raise ValueError("请缩小计算范围")
                if part.startswith(("听说", "据说", "预计", "估计")) or "不是" in part:
                    event["evidence"] = ("negation" if "不是" in part else "reported"
                                         if part.startswith(("听说", "据说")) else "estimate")
                    raise ValueError("请区分转述、否定、预计与核实值")
                if m := re.fullmatch(r"如果(.+?)则(.+)", part):
                    choices = readings(m[2])
                    if (layers or len(choices) != 1 or choices[0].mode or
                            choices[0].field not in ("预算", "时间") or len(guards) >= 4):
                        raise ValueError("只支持至多四个共同资源条件")
                    c = choices[0]
                    event.update(condition=condition(m[1]), attribute=c.field,
                                 amount=int(c.number)*UNITS[c.field][c.unit], evidence="UNKNOWN")
                    guards.append(event)
                    continue
                if part in ("返回现实", "返回上一层"):
                    if not layers:
                        raise ValueError("当前没有假设")
                    if part == "返回现实":
                        layers.clear()
                    else:
                        layers.pop()
                    subject = last = None
                    continue
                if back := re.match(r"追溯第([1-9][0-9]?)轮(?=更正|实际)", part):
                    if int(back[1]) > turn.turn_index+1 or layers:
                        raise ValueError("请核实事件时间")
                    event["occurred"] = turns[int(back[1])-1].revision
                    part = part[back.end():]
                if p := PERIOD.match(part):
                    if period and p[0] != period:
                        raise ValueError("请统一周期")
                    period = p[0]
                    part = part[p.end():]
                if m := re.fullmatch(r"已到账([0-9]{1,9})元", part):
                    if layers or int(m[1]) in deposits:
                        raise ValueError("请核实到账是否重复或属于假设")
                    deposits.add(int(m[1]))
                    extra += int(m[1])
                    event.update(predicate="received", amount=int(m[1]), unit="元")
                    continue
                if m := re.fullmatch(rf"({NAME})编号([A-Z][A-Z0-9]{{2,15}})", part):
                    if layers or kinds.get(m[1]) != "task" or m[1] in codes or m[2] in codes.values():
                        raise ValueError("请核对任务编号")
                    codes[m[1]] = m[2]
                    event.update(predicate="identifier", args=list(m.groups()))
                    continue
                if m := re.fullmatch(rf"(更正)?({NAME})可加价值([0-9]{{1,8}})分", part):
                    if layers or kinds.get(m[2]) != "task" or (m[2] in scores) != bool(m[1]):
                        raise ValueError("请核实任务与分值")
                    scores[m[2]] = int(m[3])
                    event.update(subject=m[2], attribute="可加价值", amount=int(m[3]), unit="分")
                    continue
                if m := REL.fullmatch(part.removeprefix("撤回")):
                    withdrawn = part.startswith("撤回")
                    x, op, y = m.groups()
                    x, y = aliases.get(valid(x), x), valid(y)
                    if layers or x not in kinds:
                        raise ValueError("请先在原条件声明任务")
                    if op == "又名":
                        if withdrawn or y in kinds or y in aliases:
                            raise ValueError("别名冲突")
                        aliases[y] = x
                    else:
                        pred = "depends" if op == "依赖" else "serves"
                        y = aliases.get(y, y) if pred == "depends" else "目标:" + y
                        if pred == "serves":
                            kinds[y] = "goal"
                        atom = (pred, x, y)
                        if withdrawn and atom not in streams.values():
                            raise ValueError("未找到要撤回的关系")
                        if any(events[i].get("withdrawn") for i, value in streams.items() if value == atom):
                            raise ValueError("已撤回关系请新建试算")
                        streams[event["id"]] = atom
                        event["withdrawn"] = withdrawn
                    event.update(predicate=op, args=[x, y])
                    subject = x
                    continue
                if m := re.fullmatch(rf"({NAME})([一-鿿]{{2}})([0-9]{{1,9}})(元|分钟|级|分|米)", part):
                    # Open properties require a previously declared subject.
                    if m[4] in DISPLAY.get(m[2], ()) and m[1] in kinds and not re.search(
                            "费用|耗时|时间|预算|依赖|又名|服务|到账|不|或|每|撤回|至少|最多", part):
                        event.update(subject=m[1], attribute=m[2], amount=int(m[3]), unit=m[4], use="display")
                        continue
                if m := re.fullmatch(rf"备注({NAME})的({NAME})为(.{{1,32}})", part):
                    if m[1] not in kinds or m[2] in UNITS or UNSAFE.search(m[2]+m[3]):
                        raise ValueError("请核实备注，不要将约束放入备注")
                    event.update(subject=m[1], attribute=m[2], value=m[3], use="display")
                    continue
                options = readings(part)
                event["candidates"] = [vars(c) for c in options]
                if len(options) != 1:
                    raise ValueError("请核实未解析或有歧义的条件")
                reading, = options
                mode, name, field = reading.mode, reading.subject, reading.field
                number, unit = reading.number, reading.unit
                if field in ("预算", "时间"):
                    if name:
                        raise ValueError("请明确共同资源")
                    name = "@pool"
                else:
                    name = name or subject
                    if name == "第一个修改的任务":
                        name = first
                    elif name in ("它", "刚才修改的任务"):
                        name = last
                    elif name == "另一个":
                        others = [k for k in kinds if kinds[k] == "task" and k != last]
                        name = others[0] if last and len(others) == 1 else None
                    if not name:
                        raise ValueError("请指定任务")
                    name = aliases.get(valid(name), name)
                    if mode and name not in kinds:
                        raise ValueError("请核实修改对象")
                    kinds[name] = "task"
                    subject = name
                    if mode and not layers and mode != "假设":
                        last = name
                        first = first or name
                key = name, field
                if mode == "假设":
                    layers.append({})
                    last = None
                target = layers[-1] if layers and mode != "实际" else values
                if layers and not mode:
                    raise ValueError("请明确修改范围")
                if target is values:
                    if key in values and values[key] is None:
                        raise ValueError("已撤回属性请新建试算")
                    streams[event["id"]] = key
                if key in target and not mode:
                    raise ValueError("重复条件需要明确更正")
                if mode == "撤回" and number is None and unit is None:
                    event["withdrawn"] = True
                    target[key] = None
                    event.update(predicate="withdraw", args=list(key))
                    continue
                if number is None or unit not in UNITS[field]:
                    raise ValueError("请核对数量和单位")
                amount = int(number) * UNITS[field][unit]
                event.update(subject=name, attribute=field, amount=amount,
                             unit="元" if field in ("预算", "费用") else "分钟",
                             mode=mode or "input", depth=0 if target is values else len(layers))
                if mode == "实际" and values.get(key) is not None:
                    previous = next(e for e in events if e.get("subject") == name and
                                    e.get("attribute") == field and e.get("depth") == 0)
                    feedback.append(dict(subject=name, field=field, original=previous["amount"],
                                         observed=amount, error=amount-previous["amount"], source=event["id"]))
                target[key] = amount
            except ValueError as exc:
                event["unresolved"] = str(exc)
                errors.append(f"{exc}（{event['text']}）")
    session = turns[0].session_instance
    stream = []
    for i, key in streams.items():
        e = events[i]
        stream.append(Event(session, "|".join(key), key[0], f"event/{i}",
                            sha256(e["text"].encode()).hexdigest(), turns[0].authority_generation,
                            i+1, e["occurred"], e["revision"], withdrawn=e.get("withdrawn", False)))
    tick = turns[-1].revision
    projected = view_at(stream, session, tick, tick, {e.receipt() for e in stream})
    values.clear()
    for source in projected["active"].values():
        i = int(source.split("/")[1])
        key = streams[i]
        if len(key) == 3:
            facts.append((key, True, source))
        elif "amount" in events[i]:
            values[key] = events[i]["amount"]
    for layer in layers:
        values.update(layer)
    tasks = sorted(k for k in kinds if kinds[k] == "task")
    ir = dict(version="cg06/1", catalog=catalog.revision, events=events, projection=projected, codes=codes, aliases=aliases, period=period, feedback=feedback,
              objects=[dict(name=k, type=v, id=sha256((turns[0].session_instance+"|"+k).encode()).hexdigest())
                       for k, v in kinds.items()], qualification="unconfirmed", depth=len(layers))
    result = dict(version="1.3.0", authority="NONE", scope="HYPOTHETICAL", admission="NOT_ADMITTED",
                  semantic_ir=ir, status="UNKNOWN", outcomes={"@joint": "UNKNOWN"},
                  readback=dict(query="共同资源够用吗？", options=tasks, candidate_count=1,
                                limits=[e["text"] for e in events], candidates=[]))
    if not period or not tasks:
        errors.append("请提供周期及任务")
    try:
        closure = derive(kinds, facts)
        result["derivations"] = [dict(atom=list(a), proof=p) for a, p in sorted(closure.proof.items())]
        limits = [values["@pool", "预算"] + extra, values["@pool", "时间"]]
        costs = {x: [values[x, "费用"], values[x, "耗时"]] for x in tasks}
        if None in limits or any(None in pair for pair in costs.values()):
            raise KeyError
        if not errors and confirmed:
            inputs = dict(costs=costs, limits=limits, closure=closure)
            goals = ["deficit", "bundles"]
            if scores:
                if set(scores) != set(tasks):
                    raise ValueError("请为每个任务明确可加价值")
                goals.append("opportunity")
                inputs["scores"] = scores
            if feedback:
                inputs["feedback"] = feedback
                goals.append("errors")
            outputs, trace = calculate(inputs, goals, catalog.active(as_of))
            if guards:
                if layers:
                    raise ValueError("请先退出假设")
                result["worlds"] = branches(guards, inputs, extra, catalog.active(as_of))
                ir["qualification"] = "conditional"
                result["explanations"] = [
                    "、".join(k + ("成立" if v else "不成立") for k, v in w["facts"].items()) +
                    "时，" + {"PASS": "资源足够", "FAIL": "资源不足", "CONFLICT": "条件冲突"}[w["status"]]
                    for w in result["worlds"]]
                result["question"] = {"text": "条件尚未核实，请明确哪些成立后重新试算。"}
                return result
    except (KeyError, TypeError):
        errors.append("请补全预算、时间和每项费用、耗时")
    except ValueError as exc:
        errors.append(f"请核实依赖或缩小范围（{exc}）")
    if errors:
        ir["qualification"] = "unresolved"
        ir["issues"] = errors
        result["question"] = {"text": errors[0] + "。请重新发起联合规划。"}
    elif not confirmed:
        result.update(status="NEEDS_CONFIRMATION", question={"text": f"到账按预算外新增资金计算，通勤等附加属性仅展示。核对后回复「{confirm}」。"})
    else:
        ir["qualification"] = "trial"
        totals, deficit, bundles = outputs["totals"], outputs["deficit"], outputs["bundles"]
        result["derivations"].extend(trace)
        result.update(status="INVARIANT", outcomes={"@joint": "FAIL" if any(deficit) else "PASS"},
                      methods=["closure/1"] + [row["method"]["key"] for row in trace], limits=limits, totals=totals,
                      deficit=deficit, bundles=bundles,
                      explanations=[f"{period}合计需{totals[0]}元、{totals[1]}分钟，可用{limits[0]}元、{limits[1]}分钟。",
                                    f"全部执行还缺{deficit[0]}元、{deficit[1]}分钟。" if any(deficit) else "两项资源均足够。",
                                    "仅按共同预算与总时长试算，不含分日排程。"] +
                                   ["可安排：" + ("、".join(b["tasks"]) or "暂无") for b in bundles[:6]] +
                                   [f"{f['subject']}{f['field']}相对初值变化{f['error']}" for f in feedback])
        if len(bundles) > 6:
            result["explanations"].append(f"共{len(bundles)}个不可再扩大的可行组合，此处仅列前六个。")
        if scores:
            score = outputs["opportunity"]
            result["opportunity"] = score
            result["explanations"].append(f"按给定分值，最高可得{score['best']}分。达到该分值的组合示例：" +
                                          ("、".join(score["witnesses"][0]) or "不选任务"))
            for name, loss in score["losses"].items():
                result["explanations"].append(f"必选{name}时" + ("没有可行组合。" if loss is None else f"最高分减少{loss}分。"))
    return result


def history_index(audit):
    from .decision_query import CONFIRM, RawTurn
    turns = [RawTurn(t["text"], t["session_instance"], t["revision"], i, t["authority_generation"])
             for i, t in enumerate(audit["context"]["turns"])]
    if audit["version"] in ("1.4.0","1.5.0"):
        from .decision_query import replay
        result = replay(turns, revision=audit["context"]["revision"], model_diagnostics=False)
    else:
        result = evaluate(turns, CONFIRM)
    ir = result["semantic_ir"]
    if "codes" not in ir or ir["depth"]:
        raise ValueError("请先退出假设再比较")
    return {code: dict(name=name, period=ir.get("frame", ir)["period"],
                       goals=[a["atom"][2] for a in result["derivations"]
                              if a.get("atom", [])[:2] == ["supports", name]],
                       observations=[f for f in ir["feedback"] if f["subject"] == name])
            for name, code in ir["codes"].items()}


def branches(guards, inputs, extra, methods):
    def names(expr):
        if expr[0] == "atom":
            return {expr[1]}
        return set().union(*(names(child) for child in expr[1:]))

    symbols = sorted(set().union(*(names(g["condition"]) for g in guards)))
    if len(symbols) > 4:
        raise ValueError("最多四个独立条件")
    worlds = []
    for state in product((False, True), repeat=len(symbols)):
        truth = dict(zip(symbols, state))
        overrides = {"预算": set(), "时间": set()}
        for guard in guards:
            if holds(guard["condition"], truth):
                overrides[guard["attribute"]].add(guard["amount"])
        if any(len(v) > 1 for v in overrides.values()):
            worlds.append(dict(facts=truth, status="CONFLICT"))
            continue
        limits = inputs["limits"].copy()
        for i, field in enumerate(overrides):
            if overrides[field]:
                limits[i] = next(iter(overrides[field])) + (extra if i == 0 else 0)
        result, _ = calculate({**inputs, "limits": limits}, ["deficit"], methods)
        worlds.append(dict(facts=truth, limits=limits, deficit=result["deficit"],
                           status="FAIL" if any(result["deficit"]) else "PASS"))
    return worlds
