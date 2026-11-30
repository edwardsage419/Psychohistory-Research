// Research coordination pilot only. No runtime/product dependency or automatic platform dispatch.
// node research/coordination/control.mjs --registry
// node research/coordination/control.mjs --self-test
// node research/coordination/control.mjs receipt.json [previous-receipts.json]
// Receipts describe evidence; validation checks structure, not truth. Verify files, hashes,
// actual reproduction and independent evidence separately. Do not publish private holdouts.
// Keep each receipt in its own research path; E maintains the existing single recent handoff.
// Existing CR/DH queues remain authoritative for engineering/research work, this is a routing index.
import { readFileSync } from "node:fs";
const registry = {
  "schema": 1,
  "as_of": "2026-11-30",
  "authority": {
    "main": "b669944e242bc1aab283058fa94781feb949ac17",
    "policy": "docs/PROJECT_WORKFLOW_REQUIREMENTS_V3_2_2026-11-25.md",
    "sync": "docs/RESEARCH_SYNC_WORKFLOW_2026-10-15.md",
    "admission": "NOT_ADMITTED",
    "new_cost": 0
  },
  "sources": {
    "engineering": {
      "ref": "codex/continuous-research",
      "path": "RESEARCH_STATE.json",
      "checkpoint": "0107096291bb6a9aa171cf9d9fb224fbdc700726"
    },
    "decision_research": {
      "ref": "research/autonomous-rd",
      "path": "RESEARCH_STATE.json",
      "next": "DH-005"
    },
    "formal_candidate": {
      "ref": "cea84bca34ef4c2271a4159b27b8689f678960dc",
      "pr": 70
    },
    "evaluation_candidate": {
      "ref": "a35a99565fe42400257f7b0c0e61c2d1f90da17a",
      "report": "CR12_TEMPORARY_ANALYSIS_WITHDRAWAL_FREEZE.md",
      "note": "Known frozen candidate, not claimed latest. Recheck before evaluation."
    }
  },
  "lanes": [
    {
      "id": "N",
      "owner": "language",
      "focus": "N1 joint semantic alternatives; N2 structural decoding",
      "consumer": "Codex CR02/CR03/CR06",
      "next": "run new counterexample and exact reference",
      "fallback": "synthetic constrained graph search"
    },
    {
      "id": "M",
      "owner": "math",
      "focus": "DH-005 delayed receipts; M2 shared resources",
      "consumer": "Codex CR08/CR09",
      "next": "compare state dominance under delayed receipts",
      "fallback": "finite exact enumeration"
    },
    {
      "id": "T",
      "owner": "theory",
      "focus": "T1 bounded counterfactual; T2 dynamic preference",
      "consumer": "Codex CR09/CR10",
      "next": "check existing T1/T2 results, source and new boundary",
      "fallback": "formal proof or counterexample"
    },
    {
      "id": "D",
      "owner": "data",
      "focus": "D1/D2 real supervision and provenance",
      "consumer": "Codex CR01/CR03",
      "next": "fetch licensed actual bytes and audit coverage",
      "fallback": "synthetic validator test; not real data"
    },
    {
      "id": "V",
      "owner": "validation",
      "focus": "V1 fixed candidate independent comparison",
      "consumer": "independent review / owner",
      "next": "freeze protocol and run candidate if possible",
      "fallback": "source review or independent math; dynamic remains UNKNOWN"
    },
    {
      "id": "H",
      "owner": "manual research",
      "focus": "cross-module joint solution and consumption audit",
      "consumer": "existing E handoff / Codex",
      "next": "resolve semantic-to-method-to-ledger integration gap",
      "fallback": "joint reference calculation"
    },
    {
      "id": "C",
      "owner": "Codex",
      "focus": "existing continuous research authorization",
      "consumer": "V",
      "next": "read existing engineering backlog and freeze measurable candidate",
      "fallback": "existing authorized queue; no new authority"
    }
  ],
  "metrics": [
    {
      "id": "synthetic_exact",
      "baseline": [
        1041,
        1152
      ],
      "baseline_ref": "v0.15 author",
      "direction": "higher",
      "independent": "UNKNOWN"
    },
    {
      "id": "complex_frames",
      "baseline": [
        20,
        43
      ],
      "baseline_ref": "v0.15 author",
      "direction": "higher",
      "independent": "UNKNOWN"
    },
    {
      "id": "composed_frames",
      "baseline": [
        9,
        16
      ],
      "baseline_ref": "v0.15 author",
      "direction": "higher",
      "independent": "UNKNOWN"
    },
    {
      "id": "multi_scope",
      "baseline": [
        5,
        10
      ],
      "baseline_ref": "v0.15 author",
      "direction": "higher",
      "independent": "UNKNOWN"
    },
    {
      "id": "hard_obligation",
      "baseline": [
        19,
        27
      ],
      "baseline_ref": "v0.15 author",
      "direction": "higher",
      "independent": "UNKNOWN"
    },
    {
      "id": "number_unit",
      "baseline": [
        10,
        23
      ],
      "baseline_ref": "v0.15 author",
      "direction": "higher",
      "independent": "UNKNOWN"
    },
    {
      "id": "revision_chain",
      "baseline": [
        0,
        10
      ],
      "baseline_ref": "v0.15 author",
      "direction": "higher",
      "independent": "UNKNOWN"
    },
    {
      "id": "complete_tree",
      "baseline": [
        4,
        500
      ],
      "baseline_ref": "v0.15 author",
      "direction": "higher",
      "independent": "UNKNOWN"
    },
    {
      "id": "hard_false_pass",
      "baseline": null,
      "direction": "lower",
      "independent": "UNKNOWN"
    },
    {
      "id": "native_e2e",
      "baseline": null,
      "independent": "UNKNOWN"
    },
    {
      "id": "questions",
      "baseline": null,
      "direction": "lower",
      "independent": "UNKNOWN"
    },
    {
      "id": "latency",
      "baseline": null,
      "direction": "lower",
      "independent": "UNKNOWN"
    },
    {
      "id": "actual_use",
      "baseline": null,
      "independent": "UNKNOWN"
    }
  ]
};
function validateReceipt(r, registry, prior=[]){
 const err=[]; const nonempty=x=>typeof x==="string"&&x.trim().length>0; const need=(ok,msg)=>{if(!ok)err.push(msg)};
 need(registry.lanes.some(l=>l.id===r.lane),"unknown lane");
 for(const f of ["id","problem","mechanism","scope","ref","next_action","stop_reason"])need(nonempty(r[f]),"missing "+f);
 const states=["candidate","reproduced","integration_ready","implemented","independent_reviewed","blocked","no_output"];
 need(states.includes(r.state),"invalid state");
 const classes=["formal","synthetic_executed","public_development","author_engineering","independent_dynamic","real_use","static","none"];
 need(classes.includes(r.evidence),"invalid evidence");
 need(!prior.some(p=>p.id===r.id),"duplicate receipt ID");
 const same=prior.find(p=>p.problem===r.problem&&p.mechanism===r.mechanism&&p.scope===r.scope&&p.ref===r.ref&&p.state!=="blocked"&&p.state!=="no_output");
 need(!same||nonempty(r.new_boundary),"duplicate mechanism/scope/ref without new boundary");
 need(r.cost===0,"cost must be zero");
 need(r.admission==="NOT_ADMITTED"||r.admission==="UNCHANGED","receipt cannot grant admission");
 need(r.private_data===false&&r.holdout_disclosed===false,"private/holdout exposure");
 if(["blocked","no_output"].includes(r.state)){
  need(Array.isArray(r.attempts)&&r.attempts.length>0&&r.attempts.every(a=>nonempty(a.action)&&nonempty(a.outcome)),"no actual attempt recorded");
  need(r.evidence==="none","blocked/no_output must not claim evidence");
 }else{
  for(const f of ["artifact","reproduce","result","limits","baseline","consumer"])need(nonempty(r[f]),"missing "+f);
  need(r.evidence!=="none","no evidence");
  need(r.artifact!=="status-only","status is not research");
 }
 if(["integration_ready","implemented","independent_reviewed"].includes(r.state))need(nonempty(r.interface_contract)&&nonempty(r.failure_case),"missing interface or failure case");
 if(r.state==="implemented")need(nonempty(r.implementation_ref)&&r.author_regression===true,"implementation evidence missing");
 if(r.state==="independent_reviewed"){
  need(r.lane==="V","independent review owner must be V");
  need(r.evidence==="independent_dynamic"||r.evidence==="real_use","not independent dynamic evidence");
  need(nonempty(r.protocol_ref)&&nonempty(r.candidate_ref)&&nonempty(r.comparator_ref),"missing fixed evaluation identity");
  need(r.holdout_isolated===true,"holdout isolation not recorded");
 }
 return err;
}
const fixtures = [
  [
    "valid candidate",
    {
      "id": "fixture",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "candidate",
      "evidence": "synthetic_executed",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C"
    },
    [],
    true
  ],
  [
    "no output valid",
    {
      "id": "fixture",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "no_output",
      "evidence": "none",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C",
      "attempts": [
        {
          "action": "run",
          "outcome": "unavailable"
        }
      ]
    },
    [],
    true
  ],
  [
    "no output without attempts",
    {
      "id": "fixture",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "no_output",
      "evidence": "none",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C"
    },
    [],
    false
  ],
  [
    "status only",
    {
      "id": "fixture",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "candidate",
      "evidence": "synthetic_executed",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "status-only",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C"
    },
    [],
    false
  ],
  [
    "missing baseline",
    {
      "id": "fixture",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "candidate",
      "evidence": "synthetic_executed",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "",
      "consumer": "C"
    },
    [],
    false
  ],
  [
    "duplicate ID",
    {
      "id": "fixture",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "candidate",
      "evidence": "synthetic_executed",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C"
    },
    [
      {
        "id": "fixture",
        "lane": "N",
        "problem": "p",
        "mechanism": "m",
        "scope": "s",
        "ref": "fixed",
        "next_action": "next",
        "stop_reason": "bounded test",
        "state": "candidate",
        "evidence": "synthetic_executed",
        "cost": 0,
        "admission": "NOT_ADMITTED",
        "private_data": false,
        "holdout_disclosed": false,
        "artifact": "example.py",
        "reproduce": "python example.py",
        "result": "matched",
        "limits": "synthetic",
        "baseline": "enumeration",
        "consumer": "C"
      }
    ],
    false
  ],
  [
    "duplicate work",
    {
      "id": "new",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "candidate",
      "evidence": "synthetic_executed",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C"
    },
    [
      {
        "id": "fixture",
        "lane": "N",
        "problem": "p",
        "mechanism": "m",
        "scope": "s",
        "ref": "fixed",
        "next_action": "next",
        "stop_reason": "bounded test",
        "state": "candidate",
        "evidence": "synthetic_executed",
        "cost": 0,
        "admission": "NOT_ADMITTED",
        "private_data": false,
        "holdout_disclosed": false,
        "artifact": "example.py",
        "reproduce": "python example.py",
        "result": "matched",
        "limits": "synthetic",
        "baseline": "enumeration",
        "consumer": "C"
      }
    ],
    false
  ],
  [
    "new boundary",
    {
      "id": "new",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "candidate",
      "evidence": "synthetic_executed",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C",
      "new_boundary": "different conditions"
    },
    [
      {
        "id": "fixture",
        "lane": "N",
        "problem": "p",
        "mechanism": "m",
        "scope": "s",
        "ref": "fixed",
        "next_action": "next",
        "stop_reason": "bounded test",
        "state": "candidate",
        "evidence": "synthetic_executed",
        "cost": 0,
        "admission": "NOT_ADMITTED",
        "private_data": false,
        "holdout_disclosed": false,
        "artifact": "example.py",
        "reproduce": "python example.py",
        "result": "matched",
        "limits": "synthetic",
        "baseline": "enumeration",
        "consumer": "C"
      }
    ],
    true
  ],
  [
    "cost",
    {
      "id": "fixture",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "candidate",
      "evidence": "synthetic_executed",
      "cost": 1,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C"
    },
    [],
    false
  ],
  [
    "admission",
    {
      "id": "fixture",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "candidate",
      "evidence": "synthetic_executed",
      "cost": 0,
      "admission": "ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C"
    },
    [],
    false
  ],
  [
    "holdout",
    {
      "id": "fixture",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "candidate",
      "evidence": "synthetic_executed",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": true,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C"
    },
    [],
    false
  ],
  [
    "integration no interface",
    {
      "id": "fixture",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "integration_ready",
      "evidence": "synthetic_executed",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C"
    },
    [],
    false
  ],
  [
    "implementation no regression",
    {
      "id": "fixture",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "implemented",
      "evidence": "synthetic_executed",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C",
      "interface_contract": "contract",
      "failure_case": "negative",
      "implementation_ref": "code"
    },
    [],
    false
  ],
  [
    "independent wrong evidence",
    {
      "id": "fixture",
      "lane": "V",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "independent_reviewed",
      "evidence": "synthetic_executed",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C",
      "interface_contract": "contract",
      "failure_case": "negative",
      "protocol_ref": "p",
      "candidate_ref": "c",
      "comparator_ref": "b",
      "holdout_isolated": true
    },
    [],
    false
  ],
  [
    "independent wrong owner",
    {
      "id": "fixture",
      "lane": "N",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "independent_reviewed",
      "evidence": "independent_dynamic",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C",
      "interface_contract": "contract",
      "failure_case": "negative",
      "protocol_ref": "p",
      "candidate_ref": "c",
      "comparator_ref": "b",
      "holdout_isolated": true
    },
    [],
    false
  ],
  [
    "independent complete",
    {
      "id": "fixture",
      "lane": "V",
      "problem": "p",
      "mechanism": "m",
      "scope": "s",
      "ref": "fixed",
      "next_action": "next",
      "stop_reason": "bounded test",
      "state": "independent_reviewed",
      "evidence": "independent_dynamic",
      "cost": 0,
      "admission": "NOT_ADMITTED",
      "private_data": false,
      "holdout_disclosed": false,
      "artifact": "example.py",
      "reproduce": "python example.py",
      "result": "matched",
      "limits": "synthetic",
      "baseline": "enumeration",
      "consumer": "C",
      "interface_contract": "contract",
      "failure_case": "negative",
      "protocol_ref": "p",
      "candidate_ref": "c",
      "comparator_ref": "b",
      "holdout_isolated": true
    },
    [],
    true
  ]
];
const args=process.argv.slice(2);
if(args[0]==="--registry"){console.log(JSON.stringify(registry,null,2))}
else if(args[0]==="--self-test"){const results=fixtures.map(([name,r,p,expected])=>({name,pass:(validateReceipt(r,registry,p).length===0)===expected}));console.log(JSON.stringify(results,null,2));process.exitCode=results.some(r=>!r.pass)?1:0}
else if(args.length){const r=JSON.parse(readFileSync(args[0],"utf8"));const prior=args[1]?JSON.parse(readFileSync(args[1],"utf8")):[];const errors=validateReceipt(r,registry,prior);console.log(JSON.stringify({valid:errors.length===0,errors},null,2));process.exitCode=errors.length?1:0}
else {console.log("Use --registry, --self-test or receipt.json [previous-receipts.json]");process.exitCode=2}
