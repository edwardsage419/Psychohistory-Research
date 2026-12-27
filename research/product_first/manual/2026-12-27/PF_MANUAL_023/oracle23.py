"""Independent bitmask aggregate oracle; synthetic verified arithmetic, not independent language evidence."""
import itertools,json
from pathlib import Path
from intent23 import evaluate
def main():
    tests=0;bad=[];sets_checked=0
    # Cross two types of resources, two mandatory levels, and diverse paired task amounts.
    plans=[[(30,1),(50,3),(70,2)],[(10,4),(50,1),(100,2)],[(0,1),(50,0),(50,1)],[(70,3),(80,3),(90,3)]]
    for cap,t,m,mt,items in itertools.product((0,100,200,300),(1,3,5,8),(0,50),(0,1),plans):
        text=f'本周有{cap}元和{t}小时，必要支出{m}元，必须保留{mt}小时，想阅读需要{items[0][0]}元和{items[0][1]}小时，想写作需要{items[1][0]}元和{items[1][1]}小时，想运动需要{items[2][0]}元和{items[2][1]}小时'
        a=evaluate([text]);names=['阅读','写作','运动']
        fits=[]
        for b in range(8):
            c=m;h=mt
            for i in range(3):
                if (b>>i)&1:c+=items[i][0];h+=items[i][1]
            if c<=cap and h<=t:fits.append(b)
            sets_checked+=1
        maximal={tuple(sorted(names[i] for i in range(3) if (b>>i)&1)) for b in fits if not any(b!=y and b&y==b for y in fits)}
        actual={tuple(x['tasks']) for x in a.get('alternatives',[])}
        expected='FEASIBLE_FOR_REPORTED_RESOURCE_ONLY' if 7 in fits else 'INSUFFICIENT'
        tests+=1
        if not(a['status']==expected and actual==maximal):bad.append(dict(text=text,expected=expected,actual=a))
    out=dict(scenarios=tests,subset_checks=sets_checked,passed=tests-len(bad),failures=bad)
    Path(__file__).with_name('oracle23.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in out.items() if k!='failures'}));assert not bad,bad[:1]
if __name__=='__main__':main()
