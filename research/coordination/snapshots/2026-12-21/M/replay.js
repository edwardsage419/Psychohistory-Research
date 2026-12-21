let n=0,impossible=0,extra=0,mismatch=0;
for(let k=0;k<4;k++)
for(let a=0;a<4;a++)
for(let b=0;b<4;b++)
for(let u=0;u<3;u++)
for(let v=0;v<3;v++)
for(let B=0;B<7;B++){
  // 完整行动枚举参照
  let X=[];
  for(let x=0;x<=a;x++)
  for(let y=0;y<=b;y++)
  for(let r=0;r<=u;r++)
  for(let s=0;s<=v;s++)
    if(x+r>=a && y+s>=b &&
       x+y+2*Math.max(r,s)<=B)
      X.push(x+y);
  let brute=Math.min(...X);

  // 最小必要追加量算法
  let ref=Infinity;
  for(let x=0;x<=a;x++)
  for(let y=0;y<=b;y++){
    let r=a-x,s=b-y;
    if(r<=u && s<=v &&
       x+y+2*Math.max(r,s)<=B)
      ref=Math.min(ref,x+y);
  }
  n++;
  if(brute!==ref)mismatch++;
  if(!isFinite(ref))impossible++;
  else if(ref>k)extra++;
}
console.log({n,impossible,extra,mismatch});
