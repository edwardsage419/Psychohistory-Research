let n=0,falseSafe=0,counts={};
for(let w=0;w<4;w++)
for(let f=0;f<16;f++)
for(let a=0;a<16;a++){
 let worlds=[0,1].filter(i=>w>>i&1);
 let feasible=worlds.length?
  [0,1].filter(j=>worlds.every(i=>f>>(2*i+j)&1)):[];
 let g=feasible.filter(j=>
  worlds.every(i=>a>>(2*i+j)&1));
 let status=!worlds.length?'CONFLICT':
  !feasible.length?'NO_ROBUST_FEASIBLE':
  !g.length?'UNRESOLVED':'COMMON';
 counts[status]=(counts[status]||0)+1;
 let naive=[0,1].filter(j=>worlds.every(i=>
  (f>>(2*i+j)&1)&&(a>>(2*i+j)&1)));
 if(!worlds.length&&naive.length)falseSafe++;
 n++;
}
console.log({n,counts,falseSafe});
