"""Check the delivered worksheet's exact formula structure and recompute its eight rows."""
from pathlib import Path
import json
from xml.etree.ElementTree import fromstring
from zipfile import ZipFile
from verify_cg12 import grid


def validate():
    with ZipFile(Path(__file__).resolve().parents[1]/"reports/cg12/CG12.xlsx") as z:
        sheets = [fromstring(z.read(f"xl/worksheets/sheet{i}.xml")) for i in (1,2)]
    assert not any(c.get("t")=="e" for s in sheets for c in s.findall(".//{*}c"))
    cells = {c.get("r"):c for c in sheets[0].findall(".//{*}c")}
    formulas = {a:c.findtext("{*}f") for a,c in cells.items()}
    assert formulas["G5"]=="SUM(I16:I23)" and formulas["I5"].endswith('IF(G5>0,"可排","冲突")))')
    assert cells["G5"].findtext("{*}v")=="2"
    patterns = []
    for row in range(16,24):
        patterns.append(tuple(int(cells[f"{a}{row}"].findtext("{*}v"))-1 for a in "ABC"))
        for col,src in zip("DE","BC"):
            assert formulas[f"{col}{row}"]=="+".join(f"IF({a}{row}=1,${src}${j},0)" for j,a in enumerate("ABC",10))
        for col,src,first in zip("FG","BC","DE"):
            assert formulas[f"{col}{row}"]==f"SUM(${src}$10:${src}$12)-{first}{row}"
        dates=",".join(f"{a}{row}>=$D${j},{a}{row}<=$E${j}" for j,a in enumerate("ABC",10))
        assert formulas[f"H{row}"]==f"IF(AND({dates}),1,0)"
        assert formulas[f"I{row}"]==f"IF(AND(H{row}=1,D{row}<=$B$5,E{row}<=$C$5,F{row}<=$B$6,G{row}<=$C$6),1,0)"
    assert len(set(patterns))==8
    matched=0
    for data,valid,simple in grid():
        windows,jobs=data["windows"],data["jobs"]
        possible=[]
        for pattern in patterns:
            if not all(min(map(int,j["days"]))<=period<=max(map(int,j["days"])) for j,period in zip(jobs,pattern)):
                continue
            for field,cap in [("cash",[w["funds"]["main"] for w in windows]),("minutes",[w["end"] for w in windows])]:
                first=sum(job[field] for job,p in zip(jobs,pattern) if p==0)
                if first>cap[0] or sum(j[field] for j in jobs)-first>cap[1]:
                    break
            else:
                possible.append(pattern)
        matched+=set(possible)==set(valid)
    return dict(formula_rows=len(patterns),exact_assignment_sets=matched,total=243)


if __name__=="__main__":
    print(json.dumps(validate()))
