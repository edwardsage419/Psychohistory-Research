let n=0,flat=0,tree=0;
for(let a of [false,true])
for(let b of [false,true])
for(let c of [false,true])
for(let i of [0,1,2]){
 let paths=[[a,b],[a,!b],[!a,c]];
 let ref=i===0?a&&b:i===1?a&&!b:!a&&c;
 let t=paths[i].every(Boolean);
 let f=paths[i][1];
 n++;
 tree+=t!==ref;
 flat+=f!==ref;
}
console.log({n,tree,flat});
