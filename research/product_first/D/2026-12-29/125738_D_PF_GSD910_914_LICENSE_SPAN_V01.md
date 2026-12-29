# D_PF_GSD910_914_LICENSE_SPAN_V01
Recovered prior unsynced asset; actual rerun 2026-12-29. NOT_ADMITTED. Public development only. Source UD Chinese GSD r2.17 train blob 9aec4ae103fb5b7218f637afd686caf3b587a8e6; LICENSE.txt blob 9af2e0b2f73cf29fe1f60cb6376b176d9c2ba846 CC BY-SA 4.0 treebank; underlying text rights separate. No original text redistributed. Input lines 26450–26700. Expected counts 28,64,12,14,39; exact reconstruction against source text. Actual:
```json
[
  {
    "id": "train-s910",
    "parallel": "zhgsd/train910",
    "tokens": 28,
    "spans": []
  },
  {
    "id": "train-s911",
    "parallel": "zhgsd/train911",
    "tokens": 64,
    "spans": []
  },
  {
    "id": "train-s912",
    "parallel": "zhgsd/train912",
    "tokens": 12,
    "spans": []
  },
  {
    "id": "train-s913",
    "parallel": "zhgsd/train913",
    "tokens": 14,
    "spans": [
      [
        11,
        13
      ],
      [
        18,
        19
      ]
    ]
  },
  {
    "id": "train-s914",
    "parallel": "zhgsd/train914",
    "tokens": 39,
    "spans": [
      [
        47,
        49
      ],
      [
        51,
        52
      ]
    ]
  }
]
```
PF-R quantity_role: s913 address and floor identifiers, not capacity. PF-P willingness_status: s914 reported unwillingness is not commitment; capacity UNKNOWN. PF-F source identity and codepoint spans. Manual relevance 2/5; three excluded. No independent holdout or real-life validation. Reproduce with source slice as content:
```js
function verify(content){return content.split(/\n\n/).filter(b=>/# sent_id = train-s91[0-4]\n/.test(b)).map(b=>{const id=b.match(/# sent_id = (.*)/)[1], original=b.match(/# text = (.*)/)[1], rows=b.split('\n').filter(l=>/^\d+\t/.test(l)).map(l=>l.split('\t'));let reconstructed=rows.map(t=>t[1]+(t[9].includes('SpaceAfter=No')?'':' ')).join('').trimEnd();if(reconstructed!==original)throw Error(id);let spans=[];let pos=0;for(const t of rows){let end=pos+Array.from(t[1]).length; if((id.endsWith('913')&&['8','12'].includes(t[0]))||(id.endsWith('914')&&['32','34'].includes(t[0])))spans.push([pos,end]);pos=end+(t[9].includes('SpaceAfter=No')?0:1)}return {id,parallel:b.match(/# parallel_id = (.*)/)[1],tokens:rows.length,spans}})}
console.log(verify(content));
```
Next s915; D2 grouping controls. Cost 0; quota unknown.
