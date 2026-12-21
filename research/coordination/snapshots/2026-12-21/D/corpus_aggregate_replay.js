// Original aggregation audit: pass full UD Chinese-GSD r2.17 CoNLL-U file,
// or the exact 17700..18600 line slice, as argv[2]. No source text is printed.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const raw = fs.readFileSync(process.argv[2] || '/dev/stdin', 'utf8');
const rows = [];
for (const block of raw.split(/\n\s*\n/)) {
  const id = block.match(/^# sent_id = (train-s(\d+))$/m);
  const sentence = block.match(/^# text = (.*)$/m);
  if (!id || !sentence || +id[2] < 626 || +id[2] > 650) continue;
  const tokens = block.split('\n').filter(v => /^\d+\t/.test(v)).map(v => v.split('\t'));
  const chars = Array.from(sentence[1]);
  let pos=0, matched=0, gaps=0;
  for (const tok of tokens) {
    while (pos < chars.length && /\s/u.test(chars[pos])) pos++;
    const form=Array.from(tok[1]);
    if (chars.slice(pos,pos+form.length).join('')===tok[1]) {
      matched++; pos+=form.length;
    } else {
      gaps++;
      let found=-1;
      for (let j=pos;j<=chars.length-form.length;j++) {
        if(chars.slice(j,j+form.length).join('')===tok[1]) {found=j;break;}
      }
      if(found>=0){pos=found+form.length;matched++;}
    }
  }
  gaps+=chars.slice(pos).filter(ch=>!/\s/u.test(ch)).length;
  rows.push({id:id[1],tokens:tokens.length,num:tokens.filter(v=>v[3]==='NUM').length,matched,gaps});
}
const sums=rows.reduce((o,x)=>(o.tokens+=x.tokens,o.num+=x.num,o.matched+=x.matched,o.gaps+=x.gaps,o),{tokens:0,num:0,matched:0,gaps:0});
assert.equal(new Set(rows.map(r=>r.id)).size,25);
assert.equal(rows.length,25);
assert.deepEqual(sums,{tokens:643,num:31,matched:643,gaps:0});
console.log(JSON.stringify({rows,sums},null,2));
