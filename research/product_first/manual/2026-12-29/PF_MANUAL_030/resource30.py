"""PF30: bridge a fresh, consented PF22 ledger to conditional new-work resource bounds.
No new accounting engine, no mutation, no inferred receipt or task/outcome identity.
"""
from datetime import datetime, timedelta, timezone
from product23 import need, norm, hashval, clock
from gateway22 import (port, month_active, check_recovery, remaining20, flow_view22,
                       overdue_status, basis_check, terminal_tasks)
from goal25 import day, DIMS
from workspace24 import exact, val

ACTION='确认以下事项均为未承诺的新任务，已登记承诺保留，另行列明未登记的必须资源，仅按当前已确认资源试算'
SAVE='确认保存基于当前已报告资源的剩余条件计划及来源，不支付、不预约、不改实际账本'
F='FEASIBLE_UNDER_DECLARED_PERIOD_CAPS'

def bounds(month, margins, free_minutes):
    """Intersection of net monthly task allowance and short-window observed headroom.
    Aggregate cash is necessary only; account assignment & contiguous time still need native witness.
    No cross-account transfer, expected receipt, or future time inferred.
    """
    need(all(type(x) is int for x in [month['cash'],month['time'],free_minutes,*margins.values()]),'integer_resource_values')
    need(month['cash']>=0 and month['time']>=0 and free_minutes>=0 and all(v>=0 for v in margins.values()),'existing_commitment_conflict')
    return dict(cash_minor=min(month['cash'],sum(margins.values())),minutes=min(month['time'],free_minutes))

def envelope(s, now):
    p=port(s);need(month_active(p),'reported_month_required')
    check_recovery(p);b=p['basis'];r=remaining20(s);flows=flow_view22(p);late=overdue_status(p)
    off=r['budget']['offset_minutes'];zone=timezone(timedelta(minutes=off))
    t=now.replace(second=0,microsecond=0);fresh=clock(b['as_of'])==t
    reason=None
    if not fresh:reason='stale_reported_basis'
    elif late['active']:reason='overdue_mandatory_payment'
    elif r['status'] not in ('CONSISTENT','CONSISTENT_WITH_FUTURE_COMMITMENTS'):reason='unresolved_existing_commitment'
    free_minutes=None;cap=None
    if not reason:
        comp=basis_check(b);free=set(comp['free'])
        for x in r['held']:
            if x['start'] is None:continue # future-only hold already deducted from monthly cap
            a=clock(x['start']);z=clock(x['end'])
            occupied={i for i in free if comp['begin']+timedelta(minutes=i*comp['step'])<z and comp['begin']+timedelta(minutes=(i+1)*comp['step'])>a}
            free-=occupied
        free_minutes=len(free)*comp['step']
        cap=bounds(r['uncommitted_cap'],r['account_margin'],free_minutes)
    # Keep reported snapshot separate from current qualification.
    packet=norm(dict(schema='pf30-resource-envelope-v1',basis_hash=hashval(b),portfolio_hash=hashval(p),
        flow_head=flows['chain_head'],as_of=b['as_of'],through=b['through'],as_of_date=clock(b['as_of']).astimezone(zone).date().isoformat(),
        month_end=clock(r['budget']['end']).astimezone(zone).date().isoformat(),currency=b['currency'],offset=off,
        reported_balances={k:v['opening'] for k,v in b['accounts'].items()},
        reported_reserve_floor={k:v['reserve'] for k,v in b['accounts'].items()},
        pending_receipts_minor=sum(v['minor'] for v in b['receipts']),
        in_transit_minor=flows['in_transit_minor'],outstanding_tracked_debt_minor=flows['outstanding_tracked_debt_minor'],
        spent=r['caps'],reserved=r['reserved'],monthly_uncommitted=r['uncommitted_cap'],
        account_margin=r['account_margin'],free_observed_minutes=free_minutes,new_work_bound=cap,
        existing_resource_status=r['status'],fresh=fresh,blocked_reason=reason,
        actual_task_identity_conflicts=sorted(terminal_tasks(p)|{x['task'] for x in r['held']}),
        whole_month_schedule_proven=False,report_is_bank_verified=False))
    return packet

def qualification(p):
    mode='RESOURCE_ENVELOPE_ONLY' if p['new_work_bound'] is not None else 'RESOURCE_ENVELOPE_BLOCKED'
    return norm(dict(status=mode,packet=p,packet_hash=hashval(p),record_write=False,
        qualification='CONFIRMED_SHORT_WINDOW_CONSERVATIVE_NEW_WORK_BOUND_NOT_WHOLE_MONTH_CAPACITY_OR_SPENDABLE_BALANCE',
        question=None if p['new_work_bound'] is not None else '请先更新实际资源及既有承诺，再重新试算。'))

def check_scope(p,scenario,ids):
    need(p['new_work_bound'] is not None,'fresh_consistent_resource_basis_required')
    need(scenario['as_of']==p['as_of_date'] and scenario['currency']==p['currency'] and scenario['timezone_offset_minutes']==p['offset'],'date_currency_timezone_scope_mismatch')
    first=scenario['periods'][0]
    need(first['kind']=='CURRENT_REPORTED','current_period_required')
    zone=timezone(timedelta(minutes=p['offset']))
    finish=datetime.combine(day(first['end']),datetime.min.time(),tzinfo=zone)
    need(day(first['start'])<=day(p['as_of_date'])<day(first['end'])<=day(p['month_end']) and clock(p['through'])<=finish,'short_window_must_fit_current_month_bucket')
    # Name collisions are refused. Absence of collision does not establish economic identity;
    # the separate explicit action attests all listed tasks are genuinely uncommitted.
    need(not set(ids)&set(p['actual_task_identity_conflicts']),'existing_or_terminal_identity_requires_explicit_task_reconciliation')

def extra_values(extra):
    exact(extra,'cash_minor minutes')
    need(all(extra[d] is not None for d in DIMS),'explicit_additional_obligations_in_both_dimensions')
    return {d:val(extra[d]) for d in DIMS}

def inject(p, period, extra, user_patches, joint=False):
    extra=extra_values(extra)
    # Net bound already protects all native obligations and existing task budget. Extra is unrecorded mandatory only.
    prefix=[0] if joint else ['periods',period]
    fields={tuple(prefix+[k,d]) for k in ('capacity','mandatory') for d in DIMS}
    need(isinstance(user_patches,list) and all(isinstance(x,dict) and isinstance(x.get('field'),list) and tuple(x['field']) not in fields for x in user_patches),'native_current_bounds_cannot_be_overridden')
    return [dict(field=prefix+[k,d],value=p['new_work_bound'][d] if k=='capacity' else extra[d]) for k in ('capacity','mandatory') for d in DIMS]+user_patches
