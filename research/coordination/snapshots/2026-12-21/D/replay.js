// 单位：千人或千个岗位
const T = {
  old: {CPS:600, CES:136},
  new: {CPS:650, CES:122}
};

let n=0, bad=0, counts={};

for(const v of Object.keys(T))
for(const s of Object.keys(T[v]))
for(const d of [
  -700,-650,-649,-620,-136,-130,
  -122,-6,0,6,122,130,136,
  620,649,650,700
])
for(const q of [0,1,10])
for(const target of ["group","individual"])
for(const compatible of [true,false]) {

  const t=T[v][s];
  const lo=d-q/2;
  const hi=d+q/2;

  const got =
    target==="individual" || !compatible
      ? "UNKNOWN"
      : lo>t ? "UP"
      : hi< -t ? "DOWN"
      : lo> -t && hi<t ? "INSIDE"
      : "BOUNDARY";

  const ref =
    target==="individual" || !compatible
      ? "UNKNOWN"
      : Math.min(lo,hi)>t ? "UP"
      : Math.max(lo,hi)<-t ? "DOWN"
      : Math.max(
          Math.abs(lo),Math.abs(hi)
        )<t ? "INSIDE"
      : "BOUNDARY";

  n++;
  bad+=Number(got!==ref);
  counts[got]=(counts[got]||0)+1;
}

console.log({n,bad,counts});
