"""One ephemeral session protocol for loopback, offline JSONL and Apple clients."""
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from secrets import token_hex
from threading import RLock
from time import monotonic
import json
import sys
from pydantic import Field

from .decision_records import DecisionRecords, canonical
from .decision_service import personal_data_root
from .local_history import ENGINE, append, check_action, read_log, project, residual
from .local_intake import intake
from .local_schedule import Plan, Strict, solve

VERSION = "cg12/1"
ACTIONS = {"save":set(),"reserve":set(),"release":set(),"delete":set(),
           "refund":{"name","cash","event_id","settled"},"settle":{"name","cash","event_id","settled"},
           "feedback":{"name","minutes"},"withdraw":{"name"},
           "report":{"name","cash"},"correct":{"name","cash"}}


class Request(Strict):
    op: str = Field(max_length=20)
    session: str = Field(default="",max_length=64)
    revision: int = Field(default=0,ge=0)
    text: str = Field(default="",max_length=2000)
    plan: Plan | None = None
    question: str = Field(default="",max_length=64)
    action: str = Field(default="",max_length=20)
    name: str = Field(default="",max_length=24)
    cash: int | None = None
    event_id: str = Field(default="",max_length=36,pattern=r"^[\w-]*$")
    settled: bool | None = None
    minutes: int | None = None
    challenge: str = Field(default="",max_length=64)
    confirm: bool = False
    backup: dict | None = None


@dataclass
class Session:
    epoch: str | None
    head: int
    revision: int = 0
    trial: dict | None = None
    pending: tuple | None = None
    question: str = ""
    expires: float = 0
    last: str = ""
    day: str = ""


class Desk:
    def __init__(self,root):
        self.store = DecisionRecords(personal_data_root(root))
        self.sessions = {}
        self.lock = RLock()

    def snapshot(self,epoch):
        if not epoch:
            return []
        with self.store._authorized(epoch) as (db,key):
            return read_log(self.store,db,key)

    def run(self,data):
        r = Request.model_validate(data)
        with self.lock:
            return self._run(r)

    def _run(self,r):
        now = monotonic()
        self.sessions = {k:s for k,s in self.sessions.items() if s.expires>now}
        epoch = self.store.status()["epoch"]
        op = r.op
        if op=="grid":
            if not r.plan:
                raise ValueError("缺少方案")
            return dict(version=VERSION,trial=solve(r.plan))
        if op in ("preview","restore","export"):
            if not epoch or not r.confirm:
                raise PermissionError("需要独立授权")
            if op=="export":
                return dict(version=VERSION,backup=self.store.export(epoch))
            result = self.store.restore(epoch,r.backup,confirm=op=="restore")
            if op=="restore":
                self.sessions.clear()
                self.snapshot(epoch)
            return dict(version=VERSION,recovery=result)
        carry = None
        if op=="grant":
            if not r.confirm:
                raise PermissionError("请单独允许本机存储")
            carry = self.sessions.get(r.session)
            if not carry or carry.revision!=r.revision or carry.epoch!=epoch:
                raise PermissionError("请重新确认当前授权")
            epoch = self.store.grant()["epoch"]
            del self.sessions[r.session]
            op = "open"
        events = self.snapshot(epoch)
        view = project(events)
        sid = r.session
        if (view["saved"] and view["saved"].get("as_of")!=date.today().isoformat()
                and view["saved"]["status"]!="NEEDS_REVIEW"):
            view["saved"] = {**view["saved"],"status":"ARCHIVED"}
        if op=="open":
            if len(self.sessions)>=64:
                self.sessions.pop(next(iter(self.sessions)))
            sid = token_hex(16)
            s = self.sessions[sid] = Session(epoch,len(events))
            s.day = date.today().isoformat()
            if carry and carry.day==s.day and carry.head==len(events):
                s.trial = carry.trial
                s.question = carry.question
        else:
            s = self.sessions.get(sid)
            if not s or s.epoch!=epoch or s.head!=len(events) or s.day!=date.today().isoformat():
                raise ValueError("授权、会话或记录已变，请重开")
        receipt = sha256(canonical(r.model_dump()).encode()).hexdigest()
        replay = op=="confirm" and receipt==s.last
        if op!="open" and not replay and r.revision!=s.revision:
            raise ValueError("此轮已过期")
        extra = {}
        if replay:
            extra["replayed"] = True
        elif op=="close":
            del self.sessions[sid]
            return dict(version=VERSION,closed=True)
        elif op=="revoke":
            if not r.confirm or not epoch:
                raise PermissionError("需要确认清除全部个人记录")
            self.store.revoke(epoch)
            self.sessions.clear()
            return dict(version=VERSION,closed=True)
        elif op in ("ask","turn","answer","resume","plan"):
            s.pending = None
            if op=="resume":
                s.trial = view["saved"]
            elif op=="plan" and r.plan:
                s.trial = solve(r.plan)
            else:
                prior = s.trial if op!="ask" else None
                if not r.text.strip() or (op!="ask" and not prior) or op=="plan":
                    raise ValueError("请先输入新问题")
                if op=="answer" and (not s.question or r.question!=s.question):
                    raise ValueError("追问已失效")
                if op=="turn" and s.question:
                    from .semantic_compiler import BOUNDED
                    if BOUNDED.fullmatch(r.text.strip()):
                        raise ValueError("请用当前追问的回答按钮")
                turn = prior.get("turn",0)+1 if prior else 0
                if turn>=16:
                    raise ValueError("请重新开始")
                if prior and prior.get("status") in ("NEEDS_REVIEW","ARCHIVED"):
                    raise ValueError("请按当前日期重新核对原始条件")
                if prior and view["held"] and prior.get("plan"):
                    raise ValueError("已有预留或已执行事项，不能移动。先审阅释放未执行部分。")
                s.trial = intake(r.text.strip(),turn,prior,op=="answer")
            if op!="resume" and s.trial:
                s.trial["as_of"] = s.day
                s.trial["engine"] = ENGINE
                if view["actual"] and op=="turn" and prior.get("plan") and s.trial.get("plan"):
                    try:
                        s.trial.update(residual(view,s.trial))
                    except ValueError:
                        s.trial = None
                        s.question = ""
                        raise
                elif (view["held"] or view["actual"]) and s.trial["status"] not in ("REVIEW","UNKNOWN"):
                    s.trial = dict(status="UNKNOWN",write=False,authority="NONE",
                                   question="已有预留或实付，请先核对已存安排和剩余额度。")
            if op=="resume" and s.trial and s.trial["status"]!="NEEDS_REVIEW" and s.trial.get("as_of")!=s.day:
                s.trial = {**s.trial,"status":"ARCHIVED"}
            s.question = token_hex(12) if s.trial and s.trial.get("question") else ""
        elif op=="review":
            s.pending = None
            if not epoch or r.action not in ACTIONS:
                raise PermissionError("请先单独授权存储及选择操作")
            if r.action=="save":
                if not s.trial:
                    raise ValueError("没有试算")
                value = s.trial
            else:
                if r.action=="reserve" and (not view["saved"] or view["saved"].get("as_of")!=s.day):
                    raise ValueError("请重新报告当前可用额度和日期")
                if r.action!="delete" and canonical(view["saved"])!=canonical(s.trial) and not (
                        s.trial and s.trial["status"]=="ARCHIVED" and r.action!="reserve"):
                    raise ValueError("请先保存修订或打开已存版本")
                value = {k:getattr(r,k) for k in ACTIONS[r.action]}
            check_action(view,r.action,value)
            challenge = token_hex(24)
            s.pending = (r.action,value,challenge,now+120)
            extra.update(review=dict(action=r.action,value=value,challenge=challenge))
        elif op=="confirm":
            pending,s.pending = s.pending,None
            if (not epoch or not r.confirm or not pending or pending[0]!=r.action
                    or pending[2]!=r.challenge or pending[3]<=now):
                raise PermissionError("请重新审阅并单独确认此操作")
            append(self.store,epoch,s.head,r.action,pending[1],receipt)
            events = self.snapshot(epoch)
            view = project(events)
            s.head = len(events)
            s.trial = view["saved"]
            s.question = ""
            s.last = receipt
            if s.trial and s.trial["status"]!="NEEDS_REVIEW" and s.trial.get("as_of")!=s.day:
                s.trial = {**s.trial,"status":"ARCHIVED"}
        elif op!="open":
            raise ValueError("不支持此操作")
        if not replay:
            s.revision += 1
        s.expires = now+900
        display = s.trial
        if display and display.get("plan") and (
                view["held"] or view["actual"] and display.get("residual",{}).get("events")!=view["payments"]
        ) and display["status"]!="NEEDS_REVIEW":
            display = {**display,"status":"ARCHIVED"}
        return dict(version=VERSION,engine=ENGINE,session=sid,revision=s.revision,generation=s.head,
                    authorized=bool(epoch),trial=display,question=s.question,home=view,**extra)


def jsonl(root):
    desk = Desk(root)
    for line in sys.stdin:
        try:
            result = desk.run(json.loads(line))
        except (ValueError,PermissionError,KeyError,TypeError):
            result = dict(version=VERSION,error="无效、未授权或已过期")
        print(canonical(result),flush=True)
    return 0
