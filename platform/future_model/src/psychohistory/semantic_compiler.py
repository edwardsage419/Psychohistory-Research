"""Source-grounded joint resource trials. No persistence or action capability."""
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import re

from .decision_language import _number
from .joint_plan import valid, ENTRY, branches
from .plan_language import LEXICON, condition
from .plan_rules import Catalog, calculate, derive

WINDOW = re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}|一次性|本周|这周|本月|这个月|下个月|下周|下月|每周|每月|今天|明天')
QUESTION = re.compile(r'(?:这两件事|这些事|资源|时间和钱)?(?:能不能一起做|能一起做吗|一起做行吗|够吗|够不够|可以一起做吗)')
MONEY = {'人民币': 'CNY', '人民币元': 'CNY', '美元': 'USD', '欧元': 'EUR', '元': None, '块钱': None, '块': None}
TIME = {'小时': 60, '分钟': 1, '个小时': 60}
NUM = r'(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+(?:[.][0-9]+)?|[零一二两三四五六七八九十百千万半]+)'
AMOUNT = re.compile(rf'(?P<qual>大约|约|至少|至多|不超过)?(?P<prefix>人民币)?'
                    rf'(?P<num>{NUM}|若干|一些|多数|少数|多數|少數)(?:[到至~](?P<end>{NUM}))?'
                    r'(?P<unit>个小时|小时|分钟|人民币元|人民币|美元|欧元|元|块钱|块)')
PRED = {word: field for field, words in LEXICON.items() for word in words}
PRED.update(dict.fromkeys(('要','需要','需','消耗'), 'task'))
PRED.update(dict.fromkeys(('只有','有','可用','另有','上限'), 'pool'))
FIELDS = {'预算': ('pool',0), '时间': ('pool',1), '费用': ('task',0), '耗时': ('task',1)}
REFS = ('它','刚才那个','上次修改的任务','另一个','第一个方案')
CONTROL = re.compile('如果|否则|除非|听说|据说|估计|预计|可能|不去|或者|或|并非|不是|“|”|据称')
PROMPT = dict(currency='请确认这些金额的共同币种，例如「币种是人民币」。', mixed='请核对不同币种，不能直接相加。',
              quantity='请确认区间、估计或不明确的数量。', period='请分别给出同一周期的资源和消耗。',
              identity='请明确任务身份及要修改的属性。', scope='请明确哪些条件在本次试算中成立。',
              property='请说明附加属性是否构成硬约束。', cycle='请核对循环依赖。',
              missing='请补全共同预算、时间及每项费用和耗时。', limit='请缩小试算范围。')


def accepts(text):
    return bool(WINDOW.search(text) and QUESTION.search(text) and re.search('小时|分钟', text)
                and re.search('元|块|人民币', text))


def scalar(m):
    """Do not round intervals, approximate values or fractional base units."""
    unit = m['unit']
    dimension = int(unit in TIME)
    currency = MONEY.get(unit)
    if m['prefix']:
        if unit != '元':
            raise ValueError('mixed')
        currency = 'CNY'
    value = _number(m['num']) if m['num'] not in ('若干','一些','多数','少数','多數','少數') else None
    amount = None
    if value is not None and not (m['end'] or m['qual']):
        n = Decimal(value) * TIME.get(unit, 1)
        if 0 <= n <= 10**10 and int(n) == n:
            amount = int(n)
    return dict(dimension=dimension, amount=amount, currency=currency, unit=unit,
                lower=value, upper=m['end'], qualifier=m['qual'], surface=m[0])


def candidates(left, right, dim, global_search=True):
    """Share quantity spans across lexical edges. Unify predicate type and argument position."""
    edges = set()
    for word, role in PRED.items():
        for link in ('', '为', '是'):
            if not right and left.endswith(word+link):
                edges.add((left[:-len(word+link)].removesuffix('的'), role))
            if global_search and right == link+word:
                edges.add((left.removesuffix('的'), role))
    if not left and not right:
        edges.add(('', 'inherit'))
    if global_search and left and not edges and not right:
        edges.add((left, 'task'))
    for name, role in sorted(edges):
        if role in FIELDS:
            role, expected = FIELDS[role]
            if expected != dim:
                continue
        if role == 'pool':
            if name not in ('', '我'):
                continue
            name = '@pool'
        elif name and name not in REFS:
            try:
                valid(name)
            except ValueError:
                continue
            if re.search('被|需要|想|花费|只有|依靠|还要|大约|有$|要$|需$|^我|[0-9]|至多|少于|多于|低于|高于|剩下|只剩|应当|尚欠|无需|花$|为$|是$|的$|共计|总共|还剩|约$', name):
                continue
        yield name, role


def relation(s):
    """Dependency voice changes which argument occupies the subject position."""
    for m in re.finditer('依赖|依靠|依存于', s):
        a,b = s[:m.start()], s[m.end():]
        if '被' in a and not b:
            patient, agent = a.split('被', 1)
            a,b = agent.removesuffix('所'), patient
        if '被' in a+b:
            raise ValueError('identity')
        yield [valid(a), valid(b)]


def check_dimensions(turns, frame, events, sources, dimensions):
    """Materialize CG05 C028 inputs from the same bindings as the CG06 consumer."""
    from .cognitive_rules import dispatch
    from .decision_query import Source, Value, World

    raw = {turn.revision: turn for turn in turns}
    values, limits = {}, []
    for dim in dimensions:
        metric = ('费用', '耗时')[dim]
        unit = ('minute' if dim else frame['currency'])
        for name, pair in [('@pool',frame['limits']), *frame['costs'].items()]:
            event = events[sources[name,dim]]
            source = Source(raw[event['revision']], *event['span'])
            n = Decimal(pair[dim])
            value = Value(n,n,unit,source)
            if name == '@pool':
                limits.append((metric,'<=',value))
            else:
                values[name,metric] = value
    return dispatch(World(values), list(frame['costs']), limits, frame['period'], 'joint', 'trial')


CLAUSE = re.compile(r'(?:[^，。；;？?\n,]|(?<=\d),(?=\d))+')
WINDOW_GROUP = re.compile(r'(?:^|(?<=[；;。]))(?=本周|下周|本月|下月|今天|明天|[0-9]{4}-)')


def compile_trial(turns, confirm, *, global_search=True):
    # Split only complete, explicitly separated resource pools. Never sum windows
    # or infer a rollover. Child spans remain offsets into the original RawTurn.
    text = turns[0].text
    starts = [m.start() for m in WINDOW_GROUP.finditer(text)]
    if len(turns)==1 and 2 <= len(starts) <= 4 and starts[0]==0:
        windows = [_compile(turns,confirm,global_search,a,b)
                   for a,b in zip(starts,starts[1:]+[len(text)])]
        if all(w['status']=='INVARIANT' for w in windows):
            periods = [w['semantic_ir']['frame']['period'] for w in windows]
            if len(set(periods))==len(periods):
                local = {p:w['outcomes']['@joint'] for p,w in zip(periods,windows)}
                return dict(version='1.4.0', authority='NONE', scope='HYPOTHETICAL', admission='NOT_ADMITTED',
                            status='UNKNOWN', outcomes={'@joint':'UNKNOWN'},local=local,
                            semantic_ir=dict(version='cg07/1',qualification='separate_windows',
                                             windows=[w['semantic_ir'] for w in windows]),
                            readback=dict(query='各周期分别够用吗？',options=[],limits=periods,
                                          candidates=[],candidate_count=1),
                            explanations=[w['explanations'][0]+('足够。' if local[p]=='PASS' else '不足。')
                                          for p,w in zip(periods,windows)],
                            question=dict(text='各周期已分别计算。请核对是否有重叠或结转。'))
    return _compile(turns,confirm,global_search)


def _compile(turns,confirm,global_search,start=0,end=None):
    period = last = None
    frame = dict(period=None, currency='UNKNOWN', limits=[None,None], costs={}, edges=[], issue='')
    codes, goals, scores, feedback = {}, {}, {}, []
    events, problems, layers, units, wanted = [], [], [], set(), set()
    facts, sources = [], {}
    refused = False
    declaration = generic = False
    modified = None
    guards, edits, alternatives = [], [], []
    explicit = bool(ENTRY.match(turns[0].text))
    truncated = None
    for turn in turns:
        subject = None
        for part in CLAUSE.finditer(turn.text,start,end if end is not None else len(turn.text)):
            if len(events) >= 64:
                truncated = [turn.revision, part.start()]
                problems.append('limit')
                break
            event = dict(text=part[0], span=list(part.span()), revision=turn.revision,
                         depth=len(layers), kind='trial', id=len(events))
            events.append(event)
            s = ENTRY.sub('',part[0].strip()) if turn is turns[0] else part[0].strip()
            if QUESTION.fullmatch(s) or s == confirm:
                event['kind'] = 'query'
                continue
            if s in ('不想回答','拒绝回答','不回答','不知道'):
                refused = True
                event['kind'] = 'refusal'
                continue
            if m := re.fullmatch('币种(?:为|是)(人民币|美元|欧元)', s):
                declaration = True
                units.add(MONEY[m[1]])
                event.update(kind='declaration', currency=MONEY[m[1]])
                continue
            if s in ('退出假设','返回父情景','退出全部假设'):
                if layers:
                    frame,last,sources,units,modified,generic,declaration = layers.pop(0 if s == '退出全部假设' else -1)
                    if s == '退出全部假设':
                        layers.clear()
                    subject = None
                else:
                    problems.append('scope')
                edits = [entry for entry in edits if entry[0] <= len(layers)]
                event['kind'] = 'restore'
                continue
            if s in ('撤回上次更正','撤回更正'):
                if edits and edits[-1][0] == len(layers):
                    _, event['withdraws'], state = edits.pop()
                    frame,last,sources,units,modified,generic,declaration = state
                    subject = None
                    event['kind'] = 'withdrawal'
                else:
                    problems.append('identity')
                continue
            if guard := re.fullmatch('如果(.+?)则(.+)',s):
                try:
                    if layers or len(guards) >= 4:
                        raise ValueError
                    tree = condition(guard[1])
                    term = guard[2]
                    m, = AMOUNT.finditer(term)
                    q = scalar(m)
                    d = q['dimension']
                    reading, = candidates(term[:m.start()],term[m.end():],d,global_search)
                    if reading[0] != '@pool' or q['amount'] is None:
                        raise ValueError
                    if not d:
                        if q['currency']:
                            units.add(q['currency'])
                        else:
                            generic = True
                    event.update(kind='conditional',condition=tree,attribute=('预算','时间')[d],
                                 amount=q['amount'],evidence='UNKNOWN',quantity=q)
                    guards.append(event)
                except ValueError:
                    problems.append('scope')
                continue
            if CONTROL.search(s):
                problems.append('scope')
                event['kind'] = 'unverified'
                s = re.sub('^(?:听说|据说|估计|预计)', '', s)
            edit = s.startswith(('更正','假设'))
            if edit:
                if s.startswith('假设'):
                    layers.append(deepcopy((frame,last,sources,units,modified,generic,declaration)))
                else:
                    edits.append((len(layers),event['id'],deepcopy((frame,last,sources,units,modified,generic,declaration))))
                event['kind'] = s[:2]
                s = s[2:]
            if m := WINDOW.search(s):
                w = {'这周':'本周','这个月':'本月','下个月':'下月'}.get(m[0],m[0])
                if '-' in w:
                    from datetime import date
                    try:
                        date.fromisoformat(w)
                    except ValueError:
                        problems.append('period')
                if period and period != w:
                    problems.append('period')
                period = period or w
                frame['period'] = period
                event['period'] = w
                s = s[:m.start()]+s[m.end():]
            try:
                if s.startswith('想'):
                    intent_names = re.split('也想|还想',s[1:])
                    wanted.update(valid(x) for x in intent_names)
                    event.update(kind='goal', tasks=intent_names)
                    continue
                if meta := re.fullmatch(r'(.+?)(编号|服务|可加价值)(.+)',s):
                    task,role,arg = meta.groups()
                    if layers or edit or task not in frame['costs']:
                        raise ValueError('identity')
                    if role == '编号':
                        if not re.fullmatch('[A-Z][A-Z0-9]{1,15}',arg) or task in codes or arg in codes.values():
                            raise ValueError('identity')
                        codes[task] = arg
                    elif role == '服务':
                        goal = '目标:' + valid(arg)
                        goals[goal] = 'goal'
                        facts.append((('serves',task,goal), True, str(event['id'])))
                    else:
                        if task in scores or not re.fullmatch('[0-9]{1,7}分',arg):
                            raise ValueError('scope')
                        scores[task] = int(arg[:-1])
                    event.update(predicate=role,args=[task,arg])
                    continue
                if links := list(relation(s)):
                    if len(links) != 1 or edit or layers:
                        raise ValueError('scope')
                    edge, = links
                    frame['edges'].append(edge)
                    facts.append((('depends', *edge), True, str(event['id'])))
                    event.update(predicate='depends', args=edge)
                    continue
                if m := re.fullmatch('(.+?)的(.+?)(?:为|是)(.+)',s):
                    if m[2] not in PRED:
                        event.update(subject=m[1], attribute=m[2], value=m[3], types=['UNKNOWN'])
                        raise ValueError('property')
                observed = s.startswith('实际')
                if observed:
                    if edit or layers:
                        raise ValueError('scope')
                    s = s[2:]
                for term in re.split('以及|和|及', s):
                    matches = list(AMOUNT.finditer(term))
                    if len(matches) != 1:
                        raise ValueError('scope')
                    m, = matches
                    q = scalar(m)
                    d = q['dimension']
                    options = list(candidates(term[:m.start()],term[m.end():],d,global_search))
                    event.setdefault('candidates',[]).append([list(x) for x in options])
                    resolved = set()
                    for name,role in options:
                        if name in REFS:
                            pool = list(frame['costs'])
                            if name == '另一个':
                                resolved.update(x for x in pool if last and x != last)
                                continue
                            if name == '第一个方案' and pool:
                                name = pool[0]
                            elif modified:
                                name = modified
                            elif len(pool) == 1 and name != '上次修改的任务':
                                name = pool[0]
                            else:
                                event['referents'] = pool
                                if edit and not layers and not guards and turn is turns[-1] and part.end() == len(turn.text):
                                    alternatives = [(name,d,q) for name in pool]
                                raise ValueError('identity')
                        if name or subject and (role == 'inherit' or subject != '@pool'):
                            resolved.add(name or subject)
                    if len(resolved) != 1:
                        raise ValueError('identity' if resolved else 'scope')
                    subject, = resolved
                    pool = subject == '@pool'
                    if edit and not pool and subject not in frame['costs']:
                        raise ValueError('identity')
                    if not pool:
                        last = subject
                    key = (subject,d)
                    values = frame['limits'] if pool else frame['costs'].setdefault(subject,[None,None])
                    q.update(subject=subject, previous=sources.get(key), before=values[d])
                    event.setdefault('bindings',[]).append(q)
                    if observed:
                        if pool or key not in sources or q['amount'] is None or values[d] is None:
                            raise ValueError('missing')
                        if d == 0 and (not q['currency'] or units != {q['currency']}):
                            raise ValueError('mixed')
                        event['kind'] = 'observation'
                        feedback.append(dict(subject=subject, field=('费用','耗时')[d],
                                             original=values[d], observed=q['amount'],
                                             error=q['amount']-values[d], reference=sources[key],
                                             observation=event['id'], method='absolute-error/1'))
                        continue
                    if key in sources and not edit or edit and key not in sources:
                        raise ValueError('identity')
                    if edit and not pool:
                        modified = subject
                    if not d and not q['currency']:
                        generic = True
                    if q['currency']:
                        units.add(q['currency'])
                    if q['amount'] is None:
                        problems.append('quantity')
                    values[d] = q['amount']
                    sources[key] = event['id']
            except ValueError as exc:
                reason = str(exc) if str(exc) in PROMPT else 'scope'
                problems.append(reason)
                event['blocked'] = reason
        if truncated:
            break
    costs = frame['costs']
    if not period or not costs or not wanted <= costs.keys() or any(
            None in pair for pair in [frame['limits'],*costs.values()]):
        problems.append('missing')
    if generic and units and not declaration:
        problems.append('mixed')
    elif len(units) == 1:
        frame['currency'] = next(iter(units))
    elif units:
        problems.append('mixed')
    elif not explicit:
        problems.append('refused' if refused else 'currency')
    if scores and set(scores) != set(costs):
        problems.append('missing')
    if len(costs) > 10:
        problems.append('limit')
    try:
        closure = derive(dict.fromkeys(costs,'task') | goals,facts)
        if any(('needs',x,x) in closure.proof for x in costs):
            problems.append('cycle')
    except ValueError:
        problems.append('identity')
        closure = None
    frame['issue'] = problems[0] if problems else ''
    objects = [dict(name=x,type='task',id=sha256(f'{turns[0].session_instance}|{period}|{x}'.encode()).hexdigest())
               for x in costs]
    ir = dict(version='cg07/1', frame=frame, codes=codes, feedback=feedback, events=events, objects=objects, depth=len(layers),
              issues=sorted(set(problems)), unexplored_from=truncated, qualification='unconfirmed',
              sources=[t.describe() for t in turns], query='@joint', authority='NONE')
    result = dict(version='1.4.0', authority='NONE', admission='NOT_ADMITTED', scope='HYPOTHETICAL',
                  status='UNKNOWN', outcomes={'@joint':'UNKNOWN'}, semantic_ir=ir,
                  readback=dict(query='共同资源够用吗？', options=list(costs), limits=[e['text'] for e in events],
                                candidates=[], candidate_count=int(not problems)))
    if guards and not problems:
        try:
            worlds = branches(guards,dict(costs=costs,limits=frame['limits'],closure=closure),0,Catalog().active(0))
        except ValueError:
            ir['unexplored_from'] = ['conditions',0]
            problems.append('limit')
            ir['issues'].append('limit')
            frame['issue'] = 'limit'
        else:
            result['worlds'] = worlds
            ir['qualification'] = 'conditional'
            result['explanations'] = ['、'.join(k + ('成立' if v else '不成立') for k,v in w['facts'].items()) +
                                      '时，' + {'PASS':'足够','FAIL':'不足','CONFLICT':'条件冲突'}[w['status']]
                                      for w in worlds]
            if not refused:
                result['question'] = dict(text='请核对哪些条件成立。')
            return result
    if problems:
        if problems == ['identity'] and alternatives and len(alternatives) == len(costs) and units:
            evaluations = []
            for name,d,q in alternatives:
                if q['amount'] is None or not d and q['currency'] != frame['currency']:
                    break
                changed = deepcopy(costs)
                changed[name][d] = q['amount']
                out,_ = calculate(dict(costs=changed,limits=frame['limits']),['deficit'],Catalog().active(0))
                evaluations.append(dict(subject=name, deficit=out['deficit'],totals=out['totals']))
            if evaluations and len(evaluations) == len(alternatives):
                ir['alternatives'] = evaluations
                result['readback']['candidate_count'] = len(evaluations)
                result['local'] = {}
                for i,metric in enumerate(('money','time')):
                    outcomes = {'FAIL' if e['deficit'][i] else 'PASS' for e in evaluations}
                    result['local'][metric] = next(iter(outcomes)) if len(outcomes)==1 else 'UNKNOWN'
                result['explanations'] = ['仅比较不同指代下的资源，不确认更正对象。']
        if not refused:
            result['question'] = dict(text=PROMPT[problems[0]])
            if len(turns)>1 and turns[-1].text.strip() in {t.text.strip() for t in turns[1:-1]}:
                result.pop('question')
                ir['repeat'] = 'same session and identical answer'
        if set(problems) <= {'currency','refused','mixed'}:
            minutes = sum(pair[1] for pair in costs.values())
            status, checks, proofs = check_dimensions(turns,frame,events,sources,[1])
            result.update(partial_minutes=minutes, local=dict(time=status), checks=checks, proofs=proofs)
            result['explanations'] = [f'仅核对总时长，需{minutes}分钟，可用{frame["limits"][1]}分钟。']
        return result
    if explicit and turns[-1].text.strip() != confirm:
        result.update(status='NEEDS_CONFIRMATION',question=dict(text=f'不推定币种，仅比较同口径数值。核对后回复「{confirm}」。'))
        return result
    inputs = dict(costs=costs,limits=frame['limits'],closure=closure)
    targets = ['deficit','bundles']
    if scores:
        inputs['scores'] = scores
        targets.append('opportunity')
    if feedback:
        inputs['feedback'] = feedback
        targets.append('errors')
    outputs, trace = calculate(inputs,targets,Catalog().active(0))
    for row in trace:
        if row['method']['units'] == ('CNY','min'):
            row['method']['units'] = (frame['currency'],'min')
    if scores:
        result['opportunity'] = outputs['opportunity']
    if feedback:
        result['errors'] = outputs['errors']
    if units:
        status, checks, proofs = check_dimensions(turns,frame,events,sources,[0,1])
        result.update(checks=checks, proofs=proofs)
        if status != ('FAIL' if any(outputs['deficit']) else 'PASS'):
            ir['issues'].append('disagreement')
            result['question'] = dict(text='方法结论不一致，请重新核对资源。')
            return result
    ir['qualification'] = 'trial'
    unit = frame['currency'] if units else '同口径单位'
    totals = outputs['totals']
    result.update(status='INVARIANT', outcomes={'@joint':'FAIL' if any(outputs['deficit']) else 'PASS'},
                  methods=['closure/1']+[t['method']['key'] for t in trace],
                  derivations=[dict(atom=list(a), proof=p) for a,p in sorted(closure.proof.items())]+trace,
                  totals=totals, limits=frame['limits'], deficit=outputs['deficit'], bundles=outputs['bundles'],
                  explanations=[f'{period}合计需{totals[0]} {unit}、{totals[1]}分钟。仅试算共同资源，不含分日排程。'])
    return result
