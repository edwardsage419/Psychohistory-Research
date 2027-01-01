import {useState, useEffect, useRef} from 'react'
import './localDesk.css'
import {LocalComparison,type Comparison} from './LocalComparison'

const examples = [
  ['比较取舍','A卡100元，B卡110元，可用4小时，前置P用A卡40元1小时，可选X用A卡60元1小时依赖P，可选Y用B卡70元1小时依赖P，可选Z用B卡40元2小时'],
  ['退款与换卡','A卡500元，B卡200元，A卡已付240元，该笔退款60元到账未定，周六印刷用A卡120元，周日装订用A卡或B卡150元，各1小时，印刷在先，哪些可行'],
  ['结余与折扣','上月结余480元，本月新到账90元，预留70元，买3本画册每本180元，商品打9折，另收手续费8元'],
  ['两笔采购','今天预算700人民币，留100人民币，摄影360人民币，装裱280人民币'],
  ['周末改期','周六 9:00-12:00 主卡500人民币，周日 9:00-12:00 主卡500人民币，摄影300人民币2小时限周六，装裱300人民币2小时限周六依赖摄影'],
  ['投入复盘','上周计划投入6小时学编程，实际记录了4小时。']
]
const titles:Record<string,string> = {NEEDS_REVIEW:'旧版结果待核，请按原始条件重新试算',CONDITIONAL:'逐项核对条件',OPTIONS:'可行组合 · 由你选择',ARCHIVED:'已冻结的原计划，不能作为当前可执行结论',TOTAL_ONLY:'按已列总量，够用',INSUFFICIENT:'现有资源不够',SCHEDULED:'在给定时段内能排下',INFEASIBLE:'这些安排有冲突',UNKNOWN:'暂时不能确定',REVIEW:'计划与实际投入'}
const labels:Record<string,string> = {refund:'登记待收退款',settle:'记录退款已到账',save:'保存当前方案',reserve:'预留整组资源',release:'释放未执行预留',report:'记录已完成和实付',correct:'更正实付',feedback:'记录或更正投入',withdraw:'撤回投入反馈',delete:'删除本工作台方案及关联历史'}
type Job={name:string,account:string,cash:number,minutes:number,after:string[]}
type Dimension={capacity:number|null,mandatory:number,task:number,pending:number,required:number,remaining:number|null}
type Trial=Comparison&{status:string,question?:string,dimensions?:Record<string,Dimension>,currency?:string,
  alternatives?:string[][],actual?:number,forecast?:number,delta?:number,conflicts?:string[],
  changes?:{before:{name:string,literal:string},after:{literal:string}}[],change?:string,
  schedule?:{day:string,name:string,start:number,end:number}[],plan?:{jobs:Job[]},gaps?:{minutes:number,cash:number}}
type Home={refunds:Record<string,{name:string,cash:number,event_id:string,settled:boolean}>,saved?:Trial,held:boolean,actual:Record<string,{cash:number}>,feedback:Record<string,{minutes:number}>,
  balances:{day:string,account:string,remaining:number}[],history:{action:string,at:string,value:unknown}[]}
type State={session:string,revision:number,question:string,generation:number,trial?:Trial,authorized:boolean,
  home:Home,review?:{challenge:string,action:string,value:unknown}}
type Payload=Record<string,unknown>
const clock=(m:number)=>String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0')
const money=(n:number,c?:string)=>String(n/100)+(c==='CNY'?' 人民币':c?' '+c:' 元')
function Result({t}:{t:Trial}){
  return <section className={'localResult '+t.status} aria-live="polite">
    <h2>{titles[t.status]}</h2>
    {t.status!=='NEEDS_REVIEW'&&t.status!=='ARCHIVED'&&<LocalComparison t={t}/>}
    {t.status!=='NEEDS_REVIEW'&&Object.entries(t.dimensions??{}).map(([d,r])=>{
      const unit=(n:number)=>d==='cash'?money(n,t.currency):n+' 分钟'
      if(t.status==='REVIEW')return null
      return <div className="localSum" key={d}>
        <strong>{r.remaining===null?'还需确认总量':(r.remaining<0?'缺 ':'余 ')+unit(Math.abs(r.remaining))}</strong>
        <div>需要 {unit(r.required)}，其中必留 {unit(r.mandatory)}{r.capacity!==null?'，可用 '+unit(r.capacity):''}</div>
        {r.pending>0&&<p>未到账 {unit(r.pending)} 已排除</p>}
      </div>
    })}
    {t.delta!==undefined&&<p>计划 {t.forecast} 分钟，实际 {t.actual} 分钟，相差 {t.delta} 分钟。成果与原因未知。</p>}
    {t.changes?.map(({before,after},i)=><p key={i}>{before.name} 从 {before.literal} 改为 {after.literal}</p>)}
    {t.change&&<p>修改前为「{titles[t.change]}」</p>}
    {!!t.alternatives?.length&&<p>若只考虑已列总量，可选择 {t.alternatives.map(g=>g.join(' + ')).join(' 或 ')}。由你决定取舍。</p>}
    {t.gaps&&(t.gaps.cash>0||t.gaps.minutes>0)&&<p>总量缺 {money(t.gaps.cash,t.currency)}、{t.gaps.minutes} 分钟</p>}
    {t.conflicts?.map(c=><p key={c}>{c}</p>)}
    {t.status==='INFEASIBLE'&&<p>可以调整期限或减少用量，再核对同一账户的安排。试试输入“任务名改到周日”。</p>}
    {t.status!=='NEEDS_REVIEW'&&t.schedule?.map(s=>{
      const j=t.plan!.jobs.find(x=>x.name===s.name)!
      return <div className="localSlot" key={s.name}><strong>{s.day}　{clock(s.start)}–{clock(s.end)}</strong>
        <span>{s.name} · {j.account} {money(j.cash,t.currency)} {j.after.length?' · 在 '+j.after.join('、')+' 之后':''}</span></div>
    })}
    {t.question&&<p className="localQuestion">{t.question}</p>}
    <p className="localNote">{t.plan?'按声明顺序和各期独立净额度试排，未连接银行或日历。':'仅按已列信息试算，未核实日程和其他约束。元不自动认定为人民币。'}</p>
    <details><summary>核对原文、计算和假设</summary><p>可用减必留再减新增需求。待到账不计入。排程要求同一时段连续可用，逐账户扣除已有预留，依赖先完成。金额以分记录，时间以分钟记录。</p><pre>{JSON.stringify(t,null,2)}</pre></details>
  </section>
}

export function LocalDesk({call}:{call:(data:Payload)=>Promise<State&{backup?:unknown,recovery?:{eligible?:boolean}}>}) {
  const [state,set]=useState<State>()
  const [text,edit]=useState('')
  const [busy,wait]=useState(false)
  const [error,fail]=useState('')
  const [backup,load]=useState<unknown>()
  const [name,select]=useState('')
  const [refund,setRefund]=useState('')
  const [ref,setRef]=useState('')
  const [paid,pay]=useState('')
  const [minutes,work]=useState('')
  const started=useRef(false)
  const home=state?.home, t=state?.trial, review=state?.review
  async function run(op:string,data:Payload={}) {
    if(busy)return
    wait(true);fail('')
    try {
      const result=await call({op,session:state?.session,revision:state?.revision,...data})
      if(op==='export'){
        const a=document.createElement('a')
        a.href=URL.createObjectURL(new Blob([JSON.stringify(result.backup)],{type:'application/json'}))
        a.download='个人决策备份.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
      }else if(op==='preview'){
        if(!result.recovery?.eligible)throw Error('备份未通过同一授权与当前版本检查')
        load(data.backup)
      }else{
        set(op==='restore'||op==='revoke'?await call({op:'open'}):result)
        edit('');load(undefined);pay('');work('');setRef('');setRefund('')
        if(['open','resume','ask'].includes(op))select('')
      }
    }catch(e){fail(String(e));if(op==='confirm')set(undefined)}
    finally{wait(false)}
  }
  useEffect(()=>{if(!started.current){started.current=true;void run('open')}},[])
  function cancelReview(){
    if(state?.review)set({...state,review:undefined})
  }
  const names=home?.saved?.status==='REVIEW'?['原计划']:home?.saved?.plan?.jobs.map(j=>j.name)??[]
  const item=name||names[0]
  const actual=home?.actual[item], feedback=home?.feedback[item]
  const original=home?.saved?.plan?.jobs.find(j=>j.name===item)
  const action=(key:string,data:Payload={},disabled=false)=><button type="button" className="quiet" disabled={disabled}
    onClick={()=>run('review',{action:key,...data})}>{labels[key]}</button>
  return <fieldset className="localDesk" disabled={busy} onChangeCapture={cancelReview}>
    <div className="localTop"><span>本机试算　/　{state?.authorized?'已授权本机存储':'尚未授权存储'}</span>
      <button className="quiet" onClick={()=>run('open')}>重新打开</button></div>
    {error&&<p role="alert">{error}</p>}
    {state&&<>
      {home?.saved&&<button className="localResume" onClick={()=>run('resume')}>继续已保存的安排 · {names.join('、')||titles[home.saved.status]}</button>}
      <h2>{t?'哪一项需要调整？':'这次想安排什么？'}</h2>
      <textarea aria-label="安排和条件" value={text} rows={3} maxLength={2000} onChange={e=>edit(e.target.value)}
        placeholder={t?'例如，装裱改到周日':'写下可用的钱、时间和想做的事。也可以从下方虚构示例开始。'}/>
      <div className="localActions">
        <button disabled={!text.trim()} onClick={()=>run(t?'turn':'ask',{text})}>{t?'修改并重算':'开始试算'}</button>
        {state.question&&<button disabled={!text.trim()} onClick={()=>run('answer',{text,question:state.question})}>回答当前追问</button>}
        {t&&<button className="quiet" onClick={()=>run('open')}>新问题</button>}
        {!t&&examples.map(([label,sample])=><button className="quiet" key={label} onClick={()=>edit(sample)}>{label}</button>)}
      </div>
      {t&&<Result t={t}/>}
      {!state.authorized?<div><p>默认不保存。允许本机存储后，仍需逐次确认保存、预留和实际报告。</p>
        <button onClick={()=>run('grant',{confirm:true})}>允许本机存储</button></div>:<>
        <div className="localActions">{t&&!t.hypothetical&&!['UNKNOWN','ARCHIVED','NEEDS_REVIEW'].includes(t.status)&&action('save')}
          {home?.held?action('release'):home?.saved?.status==='SCHEDULED'&&t?.status==='SCHEDULED'&&action('reserve')}</div>
        {home?.saved&&<div><h3>原计划与实际 · 第 {state.generation} 版</h3>
          {home.balances.map(b=><p key={b.day+b.account}>{b.day} {b.account} 扣除预留和实付后剩余 {money(b.remaining,home.saved?.currency)}</p>)}
          {!!names.length&&<><label>选择事项<select value={item} onChange={e=>{select(e.target.value);pay('');work('');setRef('');setRefund('')}}>{names.map(n=><option key={n}>{n}</option>)}</select></label>
            {original&&<p>预计 {money(original.cash,home.saved.currency)} · {original.minutes} 分钟{actual?'，已付 '+money(actual.cash,home.saved.currency)+'，偏差 '+money(actual.cash-original.cash,home.saved.currency):''}</p>}
            {original&&(home.held||actual)&&<div className="localActions"><label>实付金额（主币单位）<input type="number" min="0" step="0.01" value={paid} onChange={e=>pay(e.target.value)}/></label>
              {action(actual?'correct':'report',{name:item,cash:Math.round(Number(paid)*100)},!/^\d+(\.\d{1,2})?$/.test(paid))}</div>}
            {actual&&<details><summary>原路退款 · 绑定 {item}</summary>
              <p>同一编号只登记一次。确认到账前不增加可用金额。</p>
              <div className="localActions"><label>退款编号<input maxLength={36} value={ref} onChange={e=>setRef(e.target.value)}/></label>
                <label>退款金额（主币单位）<input type="number" min="0.01" step="0.01" value={refund} onChange={e=>setRefund(e.target.value)}/></label>
                {action('refund',{name:item,event_id:ref,cash:Math.round(Number(refund)*100),settled:false},
                  !ref.trim()||!/^\d+(\.\d{1,2})?$/.test(refund)||Number(refund)<=0)}</div>
              {Object.values(home.refunds??{}).filter(r=>r.name===item).map(r=><p key={r.event_id}>
                {r.event_id} · {money(r.cash,home.saved?.currency)} {r.settled?'已到账':'未到账'}
                {!r.settled&&action('settle',{...r,settled:true})}</p>)}
            </details>}
            {(actual||item==='原计划')&&<><div className="localActions"><label>投入分钟<input type="number" min="0" value={minutes} onChange={e=>work(e.target.value)}/></label>
              {action('feedback',{name:item,minutes:Number(minutes)},!/^\d+$/.test(minutes))}</div>
              {feedback&&<p>已记录 {feedback.minutes} 分钟，与原计划相差 {feedback.minutes-(original?.minutes??home.saved.forecast!)} 分钟。{action('withdraw',{name:item})}</p>}</>}
          </>}
          <details><summary>历史版本与更正记录</summary>{home.history.map((h,i)=><details key={i}><summary>{labels[h.action]} · {new Date(h.at).toLocaleString()} · {(h.value as Trial)?.sources?.at(-1)}</summary><pre>{JSON.stringify(h.value,null,2)}</pre></details>)}</details>
        </div>}
        {review&&<section role="region" aria-label="单独确认" className="localConfirm"><h3>请核对 · {labels[review.action]}</h3>
          <p>仅本机记录。保存包括原文证据。预留锁定该组资源，实际报告表示任务已完成。撤回反馈保留实付。删除会清除本组关联记录，外部备份仍须另行处理。</p>
          <pre>{JSON.stringify(review.value,null,2)}</pre>
          <button onClick={()=>run('confirm',{confirm:true,action:review.action,challenge:review.challenge})}>确认{labels[review.action]}</button>
          <button className="quiet" onClick={()=>run('open')}>放弃确认</button></section>}
      </>}
    </>}
    <details><summary>本机数据、备份与恢复</summary>
      <p>导出含其他工作流的个人记录，请私下保管。只接受同一授权下的最新签名备份。删除、撤销授权和旧版备份不能用来回退。全库撤销会同时删除其他个人工作流记录。</p>
      <div className="localActions"><button onClick={()=>run('export',{confirm:true})}>导出个人备份</button>
      {home?.saved&&action('delete')}
      <button className="quiet" onClick={()=>{if(window.confirm('清除本机全部个人工作流记录并使已有备份失效？'))void run('revoke',{confirm:true})}}>撤销全库授权并清除</button></div>
      <label>选择备份做隔离复验<input type="file" accept=".json" onChange={async e=>{
        const f=e.target.files?.[0];load(undefined)
        if(f)try{await run('preview',{confirm:true,backup:JSON.parse(await f.text())})}catch{fail('备份文件无法读取')}
      }}/></label>
      {!!backup&&<button onClick={()=>run('restore',{confirm:true,backup})}>复验通过，确认恢复</button>}
    </details>
  </fieldset>
}
