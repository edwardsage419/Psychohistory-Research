"""Public fictional product cases; not independent holdout."""
from canonical_plan import *
from copy import deepcopy

def bind(r,ref,kind,name=None,ns='local',ext=None):
    r.bind(r.owner,r.gen,ref,kind,name or ref,ns,ext or ref,'fictional owner evidence',True)
def define(r,ref,modes,preds=(),account='cashA',calendar='calA'):
    old=r.tasks.get(ref,{}).get('rev',0)
    r.define(r.owner,r.gen,ref,old,account,calendar,modes,preds,'fictional specification',True)
def m(cost,duration=1,release=0,deadline=6,mid='standard'):
    return dict(id=mid,release=release,deadline=deadline,duration=duration,cost=cost)
def plan(r,pid,opts):
    r.plan(r.owner,r.gen,pid,r.plans.get(pid,{}).get('rev',0),opts,'fictional confirmed membership',True)
def calc(r,selected=None,budget=100,horizon=6,occupied=(),basis='basis1',account='cashA',calendar='calA',scope='NEW_UNRESERVED_OR_RECONCILED_BUNDLE'):
    if selected is None:selected={k:v['rev'] for k,v in r.plans.items()}
    return evaluate(r,selected,account,calendar,horizon,budget,occupied,basis_ref=basis,scope=scope)
def seed():
    r=Registry('ownerA')
    bind(r,'cashA','account','日常账户');bind(r,'cashB','account','日常账户','other')
    bind(r,'calA','calendar','个人时间');bind(r,'calB','calendar','个人时间','other')
    for t in ('shared','learn','career','distinct','other'):bind(r,t,'task','费用相同')
    define(r,'shared',[m(30,2)]);define(r,'learn',[m(25)],('shared',));define(r,'career',[m(35)],('shared',))
    plan(r,'learning',{'setup':'shared','study':'learn'});plan(r,'careerplan',{'start':'shared','apply':'career'})
    return r

def main():
    g={};details={};r=seed()
    def blocked(fn):
        before=r.snapshot()
        try:fn()
        except Blocked:return r.snapshot()==before
        return False
    g['same_names_are_distinct']=r.resolve('local','cashA','account')!=r.resolve('other','cashB','account')
    g['unknown_name_does_not_resolve']=blocked(lambda:r.resolve('local','日常账户','account'))
    g['wrong_kind_does_not_resolve']=blocked(lambda:r.resolve('local','cashA','task'))
    g['cross_owner_mutation_denied']=blocked(lambda:r.attach_source('ownerB',r.gen,'cashA','bank','externalA','fictional',True))
    g['unconfirmed_source_denied']=blocked(lambda:r.attach_source(r.owner,r.gen,'cashA','bank','externalA','fictional',False))
    r.attach_source(r.owner,r.gen,'cashA','bank','externalA','fictional explicit reconciliation',True)
    g['confirmed_alias_same_canonical_resource']=r.resolve('bank','externalA','account')=='cashA'
    g['conflicting_external_resource_denied']=blocked(lambda:r.attach_source(r.owner,r.gen,'cashB','bank','externalA','fictional',True))
    g['stale_generation_denied']=blocked(lambda:r.attach_source(r.owner,r.gen-1,'cashA','bank','externalB','fictional',True))
    a,b=calc(r,{'learning':1}),calc(r,{'careerplan':1})
    joint=calc(r,budget=90)
    g['independent_plans_cost_55_65']=a['cost']==55 and b['cost']==65
    g['joint_shared_once_cost_90']=joint['status']=='FEASIBLE' and joint['cost']==90 and len(joint['placements'])==3
    d={p['task_id']:p for p in joint['placements']}
    g['dependencies_before_successors']=d['shared']['end']<=min(d['learn']['start'],d['career']['start'])
    g['amount_89_infeasible']=calc(r,budget=89)['status']=='INFEASIBLE'
    g['union_fixed_intervals']=intervals_to_slots([(0,2),(1,2),(2,3)],6)==(0,1,2)
    g['overlapping_occupancy_no_double_count']=calc(r,budget=90,occupied=[(0,1),(0,1),(1,2)])['status']=='FEASIBLE'
    g['insufficient_time']=calc(r,occupied=[(0,3)])['status']=='INFEASIBLE'
    g['unknown_occupancy_unknown']=calc(r,occupied=None)['status']=='UNKNOWN'
    g['reversed_interval_unknown']=calc(r,occupied=[(2,1)])['status']=='UNKNOWN'
    g['unreconciled_scope_unknown']=calc(r,scope='UNKNOWN')['status']=='UNKNOWN'
    g['stale_plan_revision_unknown']=calc(r,{'learning':2})['status']=='UNKNOWN'
    g['new_result_current']=verify_current(r,joint)
    details['joint']={'separate_costs':[a['cost'],b['cost']],'joint':joint}
    g['same_option_cannot_transfer']=blocked(lambda:plan(r,'learning',{'setup':'distinct','study':'learn'}))
    g['unconfirmed_actual_not_written']=blocked(lambda:r.complete(r.owner,r.gen,'shared','obs1',-1,'fictional',False,basis_ref='basis1'))
    g['successor_before_actual_predecessor_denied']=blocked(lambda:r.complete(r.owner,r.gen,'learn','obs1',-1,'fictional',True,basis_ref='basis1'))
    r.complete(r.owner,r.gen,'shared','obs1',-2,'fictional verified actual and reflected costs',True,basis_ref='basis1')
    observed=calc(r,budget=60);g['completion_counted_once_reflected_basis']=observed['cost']==60 and len(observed['placements'])==2
    g['prior_preview_invalidated']=not verify_current(r,joint)
    g['new_basis_requires_reconciliation']=calc(r,basis='basis2')['status']=='UNKNOWN'
    g['actual_replay_denied']=blocked(lambda:r.complete(r.owner,r.gen,'shared','obs1',-2,'fictional',True,basis_ref='basis1',supersedes='obs1'))
    g['future_completion_denied']=blocked(lambda:r.complete(r.owner,r.gen,'shared','obs2',1,'fictional',True,basis_ref='basis1',supersedes='obs1'))
    r.complete(r.owner,r.gen,'learn','obs2',-1,'fictional',True,basis_ref='basis1')
    g['actual_order_checked']=calc(r,budget=35)['cost']==35
    g['no_implicit_revision_transfer']=blocked(lambda:r.complete(r.owner,r.gen,'shared','obs3',0,'fictional',True,basis_ref='basis1'))
    r.complete(r.owner,r.gen,'shared','obs3',0,'fictional corrected',True,basis_ref='basis1',supersedes='obs1')
    g['actual_correction_invalidates_successor_order']=calc(r)['status']=='UNKNOWN'
    r.complete(r.owner,r.gen,'shared','obs4',-2,'fictional corrected',True,basis_ref='basis1',supersedes='obs3')
    g['chronology_reconciled']=calc(r,budget=35)['cost']==35
    g['cycle_rejected_unchanged']=blocked(lambda:define(r,'shared',[m(30,2)],('learn',)))
    g['unknown_predecessor_rejected']=blocked(lambda:define(r,'career',[m(35)],('other',)))
    affected=r.affected('shared');g['dependent_closure']=affected=={'tasks':['career','learn','shared'],'plans':['careerplan','learning']}
    define(r,'shared',[m(31,2)])
    g['definition_change_invalidates_plans']=calc(r)['reason']=='stale_plan_dependency_versions'
    plan(r,'learning',{'setup':'shared','study':'learn'});plan(r,'careerplan',{'start':'shared','apply':'career'})
    g['reconfirm_membership_does_not_reuse_old_completion']=calc(r)['reason']=='actual_completion_requires_reconciliation'
    r.complete(r.owner,r.gen,'shared','obs5',-2,'fictional exact reconciled',True,basis_ref='basis1',supersedes='obs4')
    r.complete(r.owner,r.gen,'learn','obs6',-1,'fictional exact reconciled',True,basis_ref='basis1',supersedes='obs2')
    g['reconciled_revision_feasible']=calc(r,budget=35)['cost']==35
    define(r,'distinct',[m(35)],account='cashB')
    plan(r,'newplan',{'apply':'distinct'})
    g['distinct_same_name_never_merged']=calc(r)['reason']=='mixed_or_unresolved_resource_identity'
    g['different_names_and_namespaces_no_automatic_merge']=calc(r,{'newplan':1},account='cashB')['cost']==35
    # Retirement never releases holdings or silently drops a requested task.
    r.retire(r.owner,r.gen,'cashB','fictional withdrawal',True)
    g['retired_resource_unknown']=calc(r,{'newplan':1},account='cashB')['status']=='UNKNOWN'
    g['retired_external_id_denied']=blocked(lambda:r.resolve('other','cashB','account'))
    g['retired_id_cannot_rebind']=blocked(lambda:bind(r,'cashB','account','new','new'))
    details['affected_by_shared_change']=affected
    details['observed_prior_cost']=observed['cost']
    details['native_solver_scope']='one discrete slot calendar and one canonical cash pool, <=6 mandatory pending tasks, contiguous mode windows'
    print(json.dumps({'classification':'SYNTHETIC_DEVELOPMENT_CONTROLS','passed':sum(g.values()),'count':len(g),'checks':g,'details':details},ensure_ascii=False,indent=2))
    assert all(g.values()),g
if __name__=='__main__':main()
