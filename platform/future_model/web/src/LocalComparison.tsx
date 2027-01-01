type Account = Record<string,number>
type Slot = {day:string,name:string,start:number,end:number}
type Balance = {day:string,account:string,remaining:number}
export type Comparison = {
  assumption?:string, sources?:string[], hypothetical?:boolean,
  budget?:{n:number,price:number,rate:number,fee:number,scope:string},
  conditions?:Account,
  portfolio?:{focus?:string,subject?:string},
  scenarios?:{account?:string,state:string,status:string,left:Account,schedule:Slot[]}[],
  choices?:{goals:string[],minutes:number,left:Account,schedule:Slot[]}[],
  differences?:{origin:number,target:number,gain:string[],give_up:string[],extra_cents:Account,extra_minutes:number}[],
  residual?:{paid:Record<string,{cash:number}>,remaining:string[],left:Balance[]}
}
const accounts=(a:Account)=>Object.entries(a).map(([k,v])=>k+'卡'+(v<0?'缺':'余')+Math.abs(v)/100+'元').join(' · ')
const clock=(m:number)=>String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0')
const delta=(n:number)=> (n<0?'释放 ':n>0?'多用 ':'不变 ')+Math.abs(n)
function Timeline({slots}:{slots:Slot[]}){
  return <>{slots.map(s=><div key={s.name}>{s.name}　{s.day==='相对时间'?'起点后':s.day} {clock(s.start)}–{clock(s.end)}</div>)}</>
}
export function LocalComparison({t}:{t:Comparison}){
  const b=t.budget
  return <>
    {t.assumption&&<p>{t.assumption}</p>}
    {b&&<p>商品 {b.n} × {b.price/100} 元 × {b.rate*10}%{b.fee?'，另收一次 '+b.fee/100+' 元':''}</p>}
    {b?.scope==='待定'&&Object.entries(t.conditions??{}).map(([k,n])=>
      <p key={k}>{k}未收款时，{n<0?'缺':'余'} {Math.abs(n)/100} 元</p>)}
    {t.portfolio?.focus&&<p>本轮修改对象为 {t.portfolio.focus}</p>}
    <div className="localChoices">
      {t.scenarios?.map((r,i)=><article key={i}>
        <strong>{r.account?t.portfolio?.subject+'用'+r.account+'卡 · ':''}退款{r.state==='pending'?'未到账':'已到账'}</strong>
        <p>{r.status==='SHORT'?'资金不足':r.status==='SCHEDULED'?'条件成立可安排':r.status==='INFEASIBLE'?'顺序或时间冲突':'未知'}　{accounts(r.left)}</p>
        <Timeline slots={r.schedule}/>
      </article>)}
      {t.choices?.map((r,i)=><article key={i}>
        <strong>{r.goals.join(' + ')||'无可加入目标'}</strong>
        <p>{accounts(r.left)} · 余 {r.minutes} 分钟</p>
        <Timeline slots={r.schedule}/>
      </article>)}
    </div>
    {t.differences?.map((d,i)=><p key={i}>
      {t.choices![d.origin].goals.join('+')} → {t.choices![d.target].goals.join('+')}　
      放弃 {d.give_up.join('、')}，新增 {d.gain.join('、')}。
      {Object.entries(d.extra_cents).map(([a,v])=>a+'卡'+delta(v/100)+' 元').join('，')}，{delta(d.extra_minutes)} 分钟
    </p>)}
    {t.residual&&<div>
      <strong>固定已执行时段，仅重排 {t.residual.remaining.join('、')}</strong>
      {Object.entries(t.residual.paid).map(([n,v])=><p key={n}>{n} 已付 {v.cash/100}（原币单位）</p>)}
      {t.residual.left.map(r=><p key={r.day+r.account}>{r.day} {r.account} 按方案余 {r.remaining/100}（原币单位）</p>)}
    </div>}
  </>
}
