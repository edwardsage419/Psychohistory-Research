# Fixed actual-weight character sequence component replay
2026-12-04, manual research. NOT_ADMITTED. Main d711039b1667ae5a526ef6d9ff3955b0f96e0397, candidate branch 14875b53d2fa3ad4a690739ee19a84e135e5b1ac, implementation 2c8f21f6bad9a69a29949884775ae8d04405d848. Read AGENTS, v3.2, sync policy, prior native-proposal-profile-and-joint-coverage blob cc36fe8143fb805c9bf5c88454363a04bb7abd8f, state, 12 main commits, 12 open PR summaries. Recent handoff search empty, unique handoff and full repository dedup unverified. Native git ls-remote in current container failed exit 128: Could not resolve host github.com. Connector fetched actual UTF-8 model content, validated SHA-256 for manifest and all three components against pinned manifest/author report. No native checkout, Python package, native API/CLI or full fusion run. Instead ran real sequence component weights in a JavaScript reimplementation of decision_sequence_language.py (blob a735a649ca83bcd3ccdeaa6c4099168b67ce99fc, lines 27–139; labels/role definitions inspected). This is actual-weight component diagnostic, NOT a rerun of v0.15.22 output or acceptance. Other two weights hash checked only.

## Verified input identities
```json
[
  {
    "file": "v15_competing_nominal_roles_fusion_zh.json",
    "blob": "607cd2378c703adb5360c9652868da017de20631",
    "sha256": "f5ec3af2261ee14fbc9e0b9061387f60ec2d0a4e2698e91edea74fd4ef6b0fd7",
    "expected": "f5ec3af2261ee14fbc9e0b9061387f60ec2d0a4e2698e91edea74fd4ef6b0fd7"
  },
  {
    "file": "v15_sequence_zh.json",
    "blob": "4cabe1ed60832351e8f69ed5972654eaff7fde73",
    "sha256": "d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5",
    "expected": "d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5"
  },
  {
    "file": "v14_structured_zh.json",
    "blob": "3ce9c27a90569678c124053f80a707cc734ad467",
    "sha256": "d9a8e4853d13cb42840df96687e042425b2547cd64a28748261d8a70529b4d2a",
    "expected": "d9a8e4853d13cb42840df96687e042425b2547cd64a28748261d8a70529b4d2a"
  },
  {
    "file": "v15_role_boundaries_zh.json",
    "blob": "93e245bde97fe290460592cd20f17703765b5e57",
    "sha256": "0ef79c07f48fec04b6d93991000983de0c08b948f6ff56d80db3998d5110dc58",
    "expected": "0ef79c07f48fec04b6d93991000983de0c08b948f6ff56d80db3998d5110dc58"
  }
]
```

## Method and boundary
24 new researcher-authored Chinese diagnostic utterances (some previously proposed paraphrases or illustrative expressions; not independent holdout). Explicit manually annotated quantity and selected role spans, not exhaustive full semantic truth. Six scope/control utterance types plus direct, historical reference and supplementary/fullwidth Unicode cases. Actual frozen sequence weight tables, no training. Reimplement native character feature functions and constrained BIO path score; compare ordinary unconstrained-quantity k=1, fixed gold quantity k=1 and k=8, and gold quantity+all selected roles forced. Actual native uses distinct decode() vs decode_paths() and heap tie ordering; JS top-path tie rules may differ, normalization uses JS lower-case rather than Python casefold (inputs Chinese and digits), no native parity test. "Unconstrained" still means BIO-constrained; quantity not fixed. Independent backward dynamic programming checks best scores within 1e-8, but shares emissions, allowed tags and anchor constraints; it does not verify native Python behavior. All forced roles are supplied, so success is reachability only, not NLU. Fixed quantity oracle leaks correct span into diagnostics; cannot infer end-to-end accuracy. Top8All is any path containing all specified roles, extras not penalized, rank zero means absent. Scope checks exact supplied span; manual role span choices may differ from native annotation. Forced score gap is best quantity-only path minus best forced path; not probability, not correctness or an automatic authority threshold. No semantic completeness, data source qualification, context resolution, full fusion, native model comparison or real user use. No actual candidate rows from native API. Do not treat absence in sequence beam as fusion failure. Compare role ambiguity and candidate recall with full fusion in future. No private data.

## Actual output
Full component replay 605 ms in JS isolate, excludes connector fetch and hashing; no RSS or device benchmark. Model weights and report identities verified as above. Results:
```json
{
  "cases": 24,
  "unconstrainedQuantityExact": 7,
  "unconstrainedAllSpecifiedRolesExact": 0,
  "quantityAnchoredTop1AllRoles": 0,
  "quantityAnchoredTop8AnyAllRoles": 0,
  "quantityAnchoredTop8AnyTarget": 9,
  "quantityAnchoredTop1Target": 6,
  "allAnchoredRolesPresent": 24,
  "backwardScoreMatches": 72,
  "validSpanChecks": 978,
  "scopeCases": 7,
  "scopeTop1Exact": 3,
  "scopeTop8Exact": 3,
  "scopeTargetJointTop8": 1,
  "families": {
    "direct": {
      "n": 9,
      "freeQ": 2,
      "freeAll": 0,
      "top1All": 0,
      "top8All": 0,
      "top1Target": 2,
      "top8Target": 2
    },
    "reference": {
      "n": 6,
      "freeQ": 3,
      "freeAll": 0,
      "top1All": 0,
      "top8All": 0,
      "top1Target": 3,
      "top8Target": 3
    },
    "unicode": {
      "n": 2,
      "freeQ": 0,
      "freeAll": 0,
      "top1All": 0,
      "top8All": 0,
      "top1Target": 1,
      "top8Target": 1
    },
    "conditional": {
      "n": 1,
      "freeQ": 0,
      "freeAll": 0,
      "top1All": 0,
      "top8All": 0,
      "top1Target": 0,
      "top8Target": 1
    },
    "reported": {
      "n": 2,
      "freeQ": 1,
      "freeAll": 0,
      "top1All": 0,
      "top8All": 0,
      "top1Target": 0,
      "top8Target": 0
    },
    "question": {
      "n": 1,
      "freeQ": 1,
      "freeAll": 0,
      "top1All": 0,
      "top8All": 0,
      "top1Target": 0,
      "top8Target": 0
    },
    "hypothetical": {
      "n": 1,
      "freeQ": 0,
      "freeAll": 0,
      "top1All": 0,
      "top8All": 0,
      "top1Target": 0,
      "top8Target": 1
    },
    "negated": {
      "n": 1,
      "freeQ": 0,
      "freeAll": 0,
      "top1All": 0,
      "top8All": 0,
      "top1Target": 0,
      "top8Target": 1
    },
    "estimated": {
      "n": 1,
      "freeQ": 0,
      "freeAll": 0,
      "top1All": 0,
      "top8All": 0,
      "top1Target": 0,
      "top8Target": 0
    }
  },
  "rows": [
    {
      "family": "direct",
      "text": "把课程的本月费用改成3元。",
      "expected": [
        [
          "quantity",
          10,
          12
        ],
        [
          "subject",
          1,
          3
        ],
        [
          "time",
          4,
          6
        ],
        [
          "metric",
          6,
          8
        ],
        [
          "operator",
          8,
          10
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": true,
        "top8Target": true
      },
      "free": [
        [
          "subject",
          "课程",
          1,
          3
        ],
        [
          "metric",
          "本月费用",
          4,
          8
        ],
        [
          "revision_marker",
          "改",
          8,
          9
        ],
        [
          "quantity",
          "成3元",
          9,
          12
        ]
      ],
      "anchoredTop1": [
        [
          "subject",
          "课程",
          1,
          3
        ],
        [
          "metric",
          "本月费用",
          4,
          8
        ],
        [
          "revision_marker",
          "改成",
          8,
          10
        ],
        [
          "quantity",
          "3元",
          10,
          12
        ]
      ],
      "forcedScoreGap": 70.0069562,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "direct",
      "text": "本月将课程预算调整为3元！",
      "expected": [
        [
          "quantity",
          10,
          12
        ],
        [
          "time",
          0,
          2
        ],
        [
          "subject",
          3,
          5
        ],
        [
          "metric",
          5,
          7
        ],
        [
          "operator",
          7,
          10
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "metric",
          "本月将课程预算",
          0,
          7
        ],
        [
          "revision_marker",
          "调整",
          7,
          9
        ],
        [
          "quantity",
          "为3元",
          9,
          12
        ]
      ],
      "anchoredTop1": [
        [
          "metric",
          "本月将课程预算调",
          0,
          8
        ],
        [
          "revision_marker",
          "整为",
          8,
          10
        ],
        [
          "quantity",
          "3元",
          10,
          12
        ]
      ],
      "forcedScoreGap": 53.8756518,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "direct",
      "text": "课程这个月花费调到三块钱。",
      "expected": [
        [
          "quantity",
          9,
          12
        ],
        [
          "subject",
          0,
          2
        ],
        [
          "time",
          2,
          5
        ],
        [
          "metric",
          5,
          7
        ],
        [
          "operator",
          7,
          9
        ]
      ],
      "flags": {
        "freeQ": true,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "metric",
          "月花费",
          4,
          7
        ],
        [
          "operator",
          "调到",
          7,
          9
        ],
        [
          "quantity",
          "三块钱",
          9,
          12
        ]
      ],
      "anchoredTop1": [
        [
          "metric",
          "月花费",
          4,
          7
        ],
        [
          "operator",
          "调到",
          7,
          9
        ],
        [
          "quantity",
          "三块钱",
          9,
          12
        ]
      ],
      "forcedScoreGap": 30.6695649,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "direct",
      "text": "课程这月的费用就按2元算吧。",
      "expected": [
        [
          "quantity",
          9,
          11
        ],
        [
          "subject",
          0,
          2
        ],
        [
          "time",
          2,
          4
        ],
        [
          "metric",
          5,
          7
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "subject",
          "程这月",
          1,
          4
        ],
        [
          "metric",
          "费用就按2元",
          5,
          11
        ]
      ],
      "anchoredTop1": [
        [
          "subject",
          "程这月",
          1,
          4
        ],
        [
          "metric",
          "费用就",
          5,
          8
        ],
        [
          "operator",
          "按",
          8,
          9
        ],
        [
          "quantity",
          "2元",
          9,
          11
        ]
      ],
      "forcedScoreGap": 34.3052176,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "direct",
      "text": "给课程追加2元的本月预算。",
      "expected": [
        [
          "quantity",
          5,
          7
        ],
        [
          "subject",
          1,
          3
        ],
        [
          "operator",
          3,
          5
        ],
        [
          "time",
          8,
          10
        ],
        [
          "metric",
          10,
          12
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "metric",
          "给课程",
          0,
          3
        ],
        [
          "subject",
          "加2元",
          4,
          7
        ],
        [
          "metric",
          "本月预",
          8,
          11
        ]
      ],
      "anchoredTop1": [
        [
          "metric",
          "给课程追",
          0,
          4
        ],
        [
          "operator",
          "加",
          4,
          5
        ],
        [
          "quantity",
          "2元",
          5,
          7
        ],
        [
          "metric",
          "本月预",
          8,
          11
        ]
      ],
      "forcedScoreGap": 42.661739,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "direct",
      "text": "我想下个月少花两元在课程上。",
      "expected": [
        [
          "quantity",
          7,
          9
        ],
        [
          "time",
          2,
          5
        ],
        [
          "subject",
          10,
          12
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "operator",
          "月少",
          4,
          6
        ],
        [
          "quantity",
          "花两元",
          6,
          9
        ]
      ],
      "anchoredTop1": [
        [
          "operator",
          "少花",
          5,
          7
        ],
        [
          "quantity",
          "两元",
          7,
          9
        ]
      ],
      "forcedScoreGap": 11.3991303,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "reference",
      "text": "把那个项目的本月费用改为3元。",
      "expected": [
        [
          "quantity",
          12,
          14
        ],
        [
          "reference",
          1,
          5
        ],
        [
          "time",
          6,
          8
        ],
        [
          "metric",
          8,
          10
        ],
        [
          "operator",
          10,
          12
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "subject",
          "个项目",
          2,
          5
        ],
        [
          "metric",
          "本月费用",
          6,
          10
        ],
        [
          "revision_marker",
          "改",
          10,
          11
        ],
        [
          "quantity",
          "为3元",
          11,
          14
        ]
      ],
      "anchoredTop1": [
        [
          "subject",
          "个项目",
          2,
          5
        ],
        [
          "metric",
          "本月费用",
          6,
          10
        ],
        [
          "revision_marker",
          "改为",
          10,
          12
        ],
        [
          "quantity",
          "3元",
          12,
          14
        ]
      ],
      "forcedScoreGap": 94.2643476,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "reference",
      "text": "下月将刚才修改的项目耗时增加2小时！",
      "expected": [
        [
          "quantity",
          14,
          17
        ],
        [
          "time",
          0,
          2
        ],
        [
          "reference",
          3,
          10
        ],
        [
          "metric",
          10,
          12
        ],
        [
          "operator",
          12,
          14
        ]
      ],
      "flags": {
        "freeQ": true,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "subject",
          "才修改",
          4,
          7
        ],
        [
          "metric",
          "项目耗时增",
          8,
          13
        ],
        [
          "operator",
          "加",
          13,
          14
        ],
        [
          "quantity",
          "2小时",
          14,
          17
        ]
      ],
      "anchoredTop1": [
        [
          "subject",
          "才修改",
          4,
          7
        ],
        [
          "metric",
          "项目耗时增",
          8,
          13
        ],
        [
          "operator",
          "加",
          13,
          14
        ],
        [
          "quantity",
          "2小时",
          14,
          17
        ]
      ],
      "forcedScoreGap": 104.1460869,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "reference",
      "text": "第一次修改的项目本月预算增加2元。",
      "expected": [
        [
          "quantity",
          14,
          16
        ],
        [
          "reference",
          0,
          8
        ],
        [
          "time",
          8,
          10
        ],
        [
          "metric",
          10,
          12
        ],
        [
          "operator",
          12,
          14
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "subject",
          "次修改",
          2,
          5
        ],
        [
          "metric",
          "项目本月预算",
          6,
          12
        ],
        [
          "operator",
          "增",
          12,
          13
        ],
        [
          "quantity",
          "加2元",
          13,
          16
        ]
      ],
      "anchoredTop1": [
        [
          "subject",
          "次修改",
          2,
          5
        ],
        [
          "metric",
          "项目本月预算增",
          6,
          13
        ],
        [
          "operator",
          "加",
          13,
          14
        ],
        [
          "quantity",
          "2元",
          14,
          16
        ]
      ],
      "forcedScoreGap": 83.3286958,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "reference",
      "text": "前者的月租改成3000元。",
      "expected": [
        [
          "quantity",
          7,
          12
        ],
        [
          "reference",
          0,
          2
        ],
        [
          "metric",
          3,
          5
        ],
        [
          "operator",
          5,
          7
        ]
      ],
      "flags": {
        "freeQ": true,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": true,
        "top8Target": true
      },
      "free": [
        [
          "reference",
          "前者",
          0,
          2
        ],
        [
          "metric",
          "月租",
          3,
          5
        ],
        [
          "revision_marker",
          "改成",
          5,
          7
        ],
        [
          "quantity",
          "3000元",
          7,
          12
        ]
      ],
      "anchoredTop1": [
        [
          "reference",
          "前者",
          0,
          2
        ],
        [
          "metric",
          "月租",
          3,
          5
        ],
        [
          "revision_marker",
          "改成",
          5,
          7
        ],
        [
          "quantity",
          "3000元",
          7,
          12
        ]
      ],
      "forcedScoreGap": 26.9799999,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "reference",
      "text": "后者的费用改为800元。",
      "expected": [
        [
          "quantity",
          7,
          11
        ],
        [
          "reference",
          0,
          2
        ],
        [
          "metric",
          3,
          5
        ],
        [
          "operator",
          5,
          7
        ]
      ],
      "flags": {
        "freeQ": true,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": true,
        "top8Target": true
      },
      "free": [
        [
          "reference",
          "后者",
          0,
          2
        ],
        [
          "metric",
          "费用",
          3,
          5
        ],
        [
          "revision_marker",
          "改为",
          5,
          7
        ],
        [
          "quantity",
          "800元",
          7,
          11
        ]
      ],
      "anchoredTop1": [
        [
          "reference",
          "后者",
          0,
          2
        ],
        [
          "metric",
          "费用",
          3,
          5
        ],
        [
          "revision_marker",
          "改为",
          5,
          7
        ],
        [
          "quantity",
          "800元",
          7,
          11
        ]
      ],
      "forcedScoreGap": 24.6965217,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "reference",
      "text": "把备选的下月费用减少2元。",
      "expected": [
        [
          "quantity",
          10,
          12
        ],
        [
          "subject",
          1,
          3
        ],
        [
          "time",
          4,
          6
        ],
        [
          "metric",
          6,
          8
        ],
        [
          "operator",
          8,
          10
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": true,
        "top8Target": true
      },
      "free": [
        [
          "subject",
          "备选",
          1,
          3
        ],
        [
          "metric",
          "下月费",
          4,
          7
        ],
        [
          "operator",
          "用减",
          7,
          9
        ],
        [
          "quantity",
          "少2元",
          9,
          12
        ]
      ],
      "anchoredTop1": [
        [
          "subject",
          "备选",
          1,
          3
        ],
        [
          "metric",
          "下月费用",
          4,
          8
        ],
        [
          "operator",
          "减少",
          8,
          10
        ],
        [
          "quantity",
          "2元",
          10,
          12
        ]
      ],
      "forcedScoreGap": 30.9921736,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "unicode",
      "text": "把𠮷计划的本月费用改成3元。",
      "expected": [
        [
          "quantity",
          11,
          13
        ],
        [
          "subject",
          1,
          4
        ],
        [
          "time",
          5,
          7
        ],
        [
          "metric",
          7,
          9
        ],
        [
          "operator",
          9,
          11
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": true,
        "top8Target": true
      },
      "free": [
        [
          "subject",
          "𠮷计划",
          1,
          4
        ],
        [
          "metric",
          "本月费用",
          5,
          9
        ],
        [
          "revision_marker",
          "改",
          9,
          10
        ],
        [
          "quantity",
          "成3元",
          10,
          13
        ]
      ],
      "anchoredTop1": [
        [
          "subject",
          "𠮷计划",
          1,
          4
        ],
        [
          "metric",
          "本月费用",
          5,
          9
        ],
        [
          "revision_marker",
          "改成",
          9,
          11
        ],
        [
          "quantity",
          "3元",
          11,
          13
        ]
      ],
      "forcedScoreGap": 70.0069562,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "unicode",
      "text": "𠮷计划下月预算改为２元。",
      "expected": [
        [
          "quantity",
          9,
          11
        ],
        [
          "subject",
          0,
          3
        ],
        [
          "time",
          3,
          5
        ],
        [
          "metric",
          5,
          7
        ],
        [
          "operator",
          7,
          9
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "metric",
          "下月预算",
          3,
          7
        ],
        [
          "revision_marker",
          "改",
          7,
          8
        ],
        [
          "quantity",
          "为２元",
          8,
          11
        ]
      ],
      "anchoredTop1": [
        [
          "metric",
          "下月预算",
          3,
          7
        ],
        [
          "revision_marker",
          "改为",
          7,
          9
        ],
        [
          "quantity",
          "２元",
          9,
          11
        ]
      ],
      "forcedScoreGap": 42.763478,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "conditional",
      "text": "如果涨价，把课程本月费用改为3元。",
      "expected": [
        [
          "quantity",
          14,
          16
        ],
        [
          "guard",
          0,
          4
        ],
        [
          "subject",
          6,
          8
        ],
        [
          "time",
          8,
          10
        ],
        [
          "metric",
          10,
          12
        ],
        [
          "operator",
          12,
          14
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": true
      },
      "free": [
        [
          "guard",
          "如果涨价",
          0,
          4
        ],
        [
          "metric",
          "课程本月费用",
          6,
          12
        ],
        [
          "revision_marker",
          "改",
          12,
          13
        ],
        [
          "quantity",
          "为3元",
          13,
          16
        ]
      ],
      "anchoredTop1": [
        [
          "guard",
          "如果涨价",
          0,
          4
        ],
        [
          "metric",
          "课程本月费用",
          6,
          12
        ],
        [
          "revision_marker",
          "改为",
          12,
          14
        ],
        [
          "quantity",
          "3元",
          14,
          16
        ]
      ],
      "forcedScoreGap": 44.8391303,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "reported",
      "text": "他说课程本月费用改成3元。",
      "expected": [
        [
          "quantity",
          10,
          12
        ],
        [
          "speaker",
          0,
          1
        ],
        [
          "subject",
          2,
          4
        ],
        [
          "time",
          4,
          6
        ],
        [
          "metric",
          6,
          8
        ],
        [
          "operator",
          8,
          10
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "metric",
          "他说课程本月费用",
          0,
          8
        ],
        [
          "revision_marker",
          "改",
          8,
          9
        ],
        [
          "quantity",
          "成3元",
          9,
          12
        ]
      ],
      "anchoredTop1": [
        [
          "metric",
          "他说课程本月费用",
          0,
          8
        ],
        [
          "revision_marker",
          "改成",
          8,
          10
        ],
        [
          "quantity",
          "3元",
          10,
          12
        ]
      ],
      "forcedScoreGap": 65.3017389,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "question",
      "text": "课程本月费用改成3元吗？",
      "expected": [
        [
          "quantity",
          8,
          10
        ],
        [
          "subject",
          0,
          2
        ],
        [
          "time",
          2,
          4
        ],
        [
          "metric",
          4,
          6
        ],
        [
          "operator",
          6,
          8
        ],
        [
          "question",
          10,
          11
        ]
      ],
      "flags": {
        "freeQ": true,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "metric",
          "课程本月费用",
          0,
          6
        ],
        [
          "revision_marker",
          "改成",
          6,
          8
        ],
        [
          "quantity",
          "3元",
          8,
          10
        ],
        [
          "question",
          "吗",
          10,
          11
        ]
      ],
      "anchoredTop1": [
        [
          "metric",
          "课程本月费用",
          0,
          6
        ],
        [
          "revision_marker",
          "改成",
          6,
          8
        ],
        [
          "quantity",
          "3元",
          8,
          10
        ],
        [
          "question",
          "吗",
          10,
          11
        ]
      ],
      "forcedScoreGap": 65.0843474,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "hypothetical",
      "text": "假设课程本月预算为3元。",
      "expected": [
        [
          "quantity",
          9,
          11
        ],
        [
          "hypothesis",
          0,
          2
        ],
        [
          "subject",
          2,
          4
        ],
        [
          "time",
          4,
          6
        ],
        [
          "metric",
          6,
          8
        ],
        [
          "operator",
          8,
          9
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": true
      },
      "free": [
        [
          "metric",
          "课程本月预",
          2,
          7
        ],
        [
          "operator",
          "算",
          7,
          8
        ],
        [
          "quantity",
          "为3元",
          8,
          11
        ]
      ],
      "anchoredTop1": [
        [
          "metric",
          "课程本月预算",
          2,
          8
        ],
        [
          "operator",
          "为",
          8,
          9
        ],
        [
          "quantity",
          "3元",
          9,
          11
        ]
      ],
      "forcedScoreGap": 23.1556522,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "negated",
      "text": "别把课程本月费用改成3元。",
      "expected": [
        [
          "quantity",
          10,
          12
        ],
        [
          "negation",
          0,
          1
        ],
        [
          "subject",
          2,
          4
        ],
        [
          "time",
          4,
          6
        ],
        [
          "metric",
          6,
          8
        ],
        [
          "operator",
          8,
          10
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": true
      },
      "free": [
        [
          "metric",
          "程本月费用",
          3,
          8
        ],
        [
          "revision_marker",
          "改",
          8,
          9
        ],
        [
          "quantity",
          "成3元",
          9,
          12
        ]
      ],
      "anchoredTop1": [
        [
          "metric",
          "程本月费用",
          3,
          8
        ],
        [
          "revision_marker",
          "改成",
          8,
          10
        ],
        [
          "quantity",
          "3元",
          10,
          12
        ]
      ],
      "forcedScoreGap": 66.7382606,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "estimated",
      "text": "课程本月费用大概3元。",
      "expected": [
        [
          "quantity",
          8,
          10
        ],
        [
          "subject",
          0,
          2
        ],
        [
          "time",
          2,
          4
        ],
        [
          "metric",
          4,
          6
        ],
        [
          "uncertainty",
          6,
          8
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "metric",
          "课程本月费",
          0,
          5
        ],
        [
          "operator",
          "用大",
          5,
          7
        ],
        [
          "quantity",
          "概3元",
          7,
          10
        ]
      ],
      "anchoredTop1": [
        [
          "metric",
          "课程本月费",
          0,
          5
        ],
        [
          "operator",
          "概",
          7,
          8
        ],
        [
          "quantity",
          "3元",
          8,
          10
        ]
      ],
      "forcedScoreGap": 40.0486952,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "direct",
      "text": "设备的下月预算更新为500元。",
      "expected": [
        [
          "quantity",
          10,
          14
        ],
        [
          "subject",
          0,
          2
        ],
        [
          "time",
          3,
          5
        ],
        [
          "metric",
          5,
          7
        ],
        [
          "operator",
          7,
          10
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": true,
        "top8Target": true
      },
      "free": [
        [
          "subject",
          "设备",
          0,
          2
        ],
        [
          "metric",
          "下月预算更新",
          3,
          9
        ],
        [
          "operator",
          "为5",
          9,
          11
        ],
        [
          "quantity",
          "00元",
          11,
          14
        ]
      ],
      "anchoredTop1": [
        [
          "subject",
          "设备",
          0,
          2
        ],
        [
          "metric",
          "下月预算更新",
          3,
          9
        ],
        [
          "operator",
          "为",
          9,
          10
        ],
        [
          "quantity",
          "500元",
          10,
          14
        ]
      ],
      "forcedScoreGap": 35.6747822,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "direct",
      "text": "将通勤本月用时减少2小时。",
      "expected": [
        [
          "quantity",
          9,
          12
        ],
        [
          "subject",
          1,
          3
        ],
        [
          "time",
          3,
          5
        ],
        [
          "metric",
          5,
          7
        ],
        [
          "operator",
          7,
          9
        ]
      ],
      "flags": {
        "freeQ": true,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "metric",
          "将通勤本月用时",
          0,
          7
        ],
        [
          "operator",
          "减少",
          7,
          9
        ],
        [
          "quantity",
          "2小时",
          9,
          12
        ]
      ],
      "anchoredTop1": [
        [
          "metric",
          "将通勤本月用时",
          0,
          7
        ],
        [
          "operator",
          "减少",
          7,
          9
        ],
        [
          "quantity",
          "2小时",
          9,
          12
        ]
      ],
      "forcedScoreGap": 31.6695649,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "direct",
      "text": "住宿费用以600元为准。",
      "expected": [
        [
          "quantity",
          5,
          9
        ],
        [
          "subject",
          0,
          2
        ],
        [
          "metric",
          2,
          4
        ],
        [
          "operator",
          4,
          5
        ]
      ],
      "flags": {
        "freeQ": false,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "metric",
          "住宿费用以",
          0,
          5
        ],
        [
          "operator",
          "6",
          5,
          6
        ],
        [
          "quantity",
          "00元",
          6,
          9
        ]
      ],
      "anchoredTop1": [
        [
          "metric",
          "住宿费",
          0,
          3
        ],
        [
          "operator",
          "用以",
          3,
          5
        ],
        [
          "quantity",
          "600元",
          5,
          9
        ]
      ],
      "forcedScoreGap": 35.8721735,
      "bestAllRank": 0,
      "authority": "NONE"
    },
    {
      "family": "reported",
      "text": "同事说设备预算改成500元。",
      "expected": [
        [
          "quantity",
          9,
          13
        ],
        [
          "speaker",
          0,
          2
        ],
        [
          "subject",
          3,
          5
        ],
        [
          "metric",
          5,
          7
        ],
        [
          "operator",
          7,
          9
        ]
      ],
      "flags": {
        "freeQ": true,
        "freeAll": false,
        "top1All": false,
        "top8All": false,
        "top1Target": false,
        "top8Target": false
      },
      "free": [
        [
          "speaker",
          "同事",
          0,
          2
        ],
        [
          "metric",
          "设备预算",
          3,
          7
        ],
        [
          "revision_marker",
          "改成",
          7,
          9
        ],
        [
          "quantity",
          "500元",
          9,
          13
        ]
      ],
      "anchoredTop1": [
        [
          "speaker",
          "同事",
          0,
          2
        ],
        [
          "metric",
          "设备预算",
          3,
          7
        ],
        [
          "revision_marker",
          "改成",
          7,
          9
        ],
        [
          "quantity",
          "500元",
          9,
          13
        ]
      ],
      "forcedScoreGap": 46.8939128,
      "bestAllRank": 0,
      "authority": "NONE"
    }
  ]
}
```

## Reproduce
Get pinned v15_sequence_zh.json from repository ref above, verify SHA256, save study.js below. Run node study.js v15_sequence_zh.json. Standard JS; script verifies bytes with Node crypto, uses actual frozen model. 
```js
function study(model){
 const assert=(x,m)=>{if(!x)throw Error(m)},cp=s=>Array.from(s),J=x=>JSON.stringify(x);
 const numerals=new Set(cp("〇零一二两兩三四五六七八九十百千万萬亿億")),shape=c=>numerals.has(c)||/^\p{Nd}$/u.test(c)?"#":/^\p{P}$/u.test(c)?"P":/^\s$/u.test(c)?"s":c;
 function features(t){let chars=["^","^",...cp(t).map(c=>c.normalize("NFKC").toLowerCase()),"$","$"],s=chars.map(shape),res=[];for(let i=2;i<chars.length-2;i++)res.push([...[-2,-1,0,1,2].map(j=>`${j}:${chars[i+j]}`),"bias",`shape:${s.slice(i-1,i+2).join("")}`,`l:${chars[i-1]}${chars[i]}`,`r:${chars[i]}${chars[i+1]}`,`lc:${chars[i-2]}${chars[i-1]}`,`rc:${chars[i+1]}${chars[i+2]}`]);return res;}
 function emission(ks,table){let out={};for(let k of ks)for(let [t,w] of Object.entries(table[k]??{}))out[t]=(out[t]??0)+w;return out;}
 const edge=(a,b)=>model.transitions[a]?.[b]??0,allowed=(a,b)=>!b.startsWith("I:")||a===b||a==="B:"+b.slice(2);
 function constraints(em,anchors){
  const fixed=new Map(),closed=new Map();let end=0;
  for(let [r,a,b] of anchors.slice().sort((x,y)=>x[1]-y[1])){assert(a>=end&&a<b&&b<=em.length,"anchors");fixed.set(a,"B:"+r);for(let i=a+1;i<b;i++)fixed.set(i,"I:"+r);closed.set(b,"I:"+r);end=b;}
  return em.map((row,i)=>(fixed.has(i)?[fixed.get(i)]:[...new Set([...Object.keys(row),"O"])].filter(t=>!anchors.length||!["B:quantity","I:quantity"].includes(t)).sort()).filter(t=>t!==closed.get(i)));
 }
 function paths(em,anchors,width){
  let layer=new Map([["^",[{score:0,tags:[]}]]]),tags=constraints(em,anchors);
  for(let i=0;i<em.length;i++){let next=new Map();for(let t of tags[i]){let nodes=[];for(let [p,rs] of layer)if(allowed(p,t))for(let r of rs)nodes.push({score:r.score+edge(p,t)+(em[i][t]??0),parent:p,tags:[...r.tags,t]});
    nodes.sort((a,b)=>b.score-a.score||(a.parent<b.parent?1:a.parent>b.parent?-1:0));if(nodes.length)next.set(t,nodes.slice(0,width));}layer=next;}
  return [...layer.values()].flat().sort((a,b)=>b.score-a.score).slice(0,width);
 }
 // Independent backward recurrence for the best score; different traversal and summation order.
 function backward(em,anchors){let tags=constraints(em,anchors),v=new Map(tags.at(-1).map(t=>[t,0]));for(let i=em.length-2;i>=0;i--){let n=new Map();for(let p of tags[i]){let values=tags[i+1].filter(t=>allowed(p,t)&&v.has(t)).map(t=>edge(p,t)+(em[i+1][t]??0)+v.get(t));if(values.length)n.set(p,Math.max(...values));}v=n;}return Math.max(...tags[0].filter(t=>allowed("^",t)&&v.has(t)).map(t=>edge("^",t)+(em[0][t]??0)+v.get(t)));}
 function spans(tags){let out=[],start=0,role=null;[...tags,"O"].forEach((t,i)=>{if(role!==null&&t!=="I:"+role){out.push([role,start,i]);role=null;}if(t.startsWith("B:")){role=t.slice(2);start=i;}});return out;}
 function at(text,role,source){let u=text.indexOf(source);assert(u>=0,"source");let s=cp(text.slice(0,u)).length;return [role,s,s+cp(source).length];}
 const cases=[
 ["direct","把课程的本月费用改成3元。","3元",[["subject","课程"],["time","本月"],["metric","费用"],["operator","改成"]]],
 ["direct","本月将课程预算调整为3元！","3元",[["time","本月"],["subject","课程"],["metric","预算"],["operator","调整为"]]],
 ["direct","课程这个月花费调到三块钱。","三块钱",[["subject","课程"],["time","这个月"],["metric","花费"],["operator","调到"]]],
 ["direct","课程这月的费用就按2元算吧。","2元",[["subject","课程"],["time","这月"],["metric","费用"]]],
 ["direct","给课程追加2元的本月预算。","2元",[["subject","课程"],["operator","追加"],["time","本月"],["metric","预算"]]],
 ["direct","我想下个月少花两元在课程上。","两元",[["time","下个月"],["subject","课程"]]],
 ["reference","把那个项目的本月费用改为3元。","3元",[["reference","那个项目"],["time","本月"],["metric","费用"],["operator","改为"]]],
 ["reference","下月将刚才修改的项目耗时增加2小时！","2小时",[["time","下月"],["reference","刚才修改的项目"],["metric","耗时"],["operator","增加"]]],
 ["reference","第一次修改的项目本月预算增加2元。","2元",[["reference","第一次修改的项目"],["time","本月"],["metric","预算"],["operator","增加"]]],
 ["reference","前者的月租改成3000元。","3000元",[["reference","前者"],["metric","月租"],["operator","改成"]]],
 ["reference","后者的费用改为800元。","800元",[["reference","后者"],["metric","费用"],["operator","改为"]]],
 ["reference","把备选的下月费用减少2元。","2元",[["subject","备选"],["time","下月"],["metric","费用"],["operator","减少"]]],
 ["unicode","把𠮷计划的本月费用改成3元。","3元",[["subject","𠮷计划"],["time","本月"],["metric","费用"],["operator","改成"]]],
 ["unicode","𠮷计划下月预算改为２元。","２元",[["subject","𠮷计划"],["time","下月"],["metric","预算"],["operator","改为"]]],
 ["conditional","如果涨价，把课程本月费用改为3元。","3元",[["guard","如果涨价"],["subject","课程"],["time","本月"],["metric","费用"],["operator","改为"]]],
 ["reported","他说课程本月费用改成3元。","3元",[["speaker","他"],["subject","课程"],["time","本月"],["metric","费用"],["operator","改成"]]],
 ["question","课程本月费用改成3元吗？","3元",[["subject","课程"],["time","本月"],["metric","费用"],["operator","改成"],["question","吗"]]],
 ["hypothetical","假设课程本月预算为3元。","3元",[["hypothesis","假设"],["subject","课程"],["time","本月"],["metric","预算"],["operator","为"]]],
 ["negated","别把课程本月费用改成3元。","3元",[["negation","别"],["subject","课程"],["time","本月"],["metric","费用"],["operator","改成"]]],
 ["estimated","课程本月费用大概3元。","3元",[["subject","课程"],["time","本月"],["metric","费用"],["uncertainty","大概"]]],
 ["direct","设备的下月预算更新为500元。","500元",[["subject","设备"],["time","下月"],["metric","预算"],["operator","更新为"]]],
 ["direct","将通勤本月用时减少2小时。","2小时",[["subject","通勤"],["time","本月"],["metric","用时"],["operator","减少"]]],
 ["direct","住宿费用以600元为准。","600元",[["subject","住宿"],["metric","费用"],["operator","以"]]],
 ["reported","同事说设备预算改成500元。","500元",[["speaker","同事"],["subject","设备"],["metric","预算"],["operator","改成"]]]
 ];
 const summary={cases:cases.length,unconstrainedQuantityExact:0,unconstrainedAllSpecifiedRolesExact:0,quantityAnchoredTop1AllRoles:0,quantityAnchoredTop8AnyAllRoles:0,quantityAnchoredTop8AnyTarget:0,quantityAnchoredTop1Target:0,allAnchoredRolesPresent:0,backwardScoreMatches:0,validSpanChecks:0,scopeCases:0,scopeTop1Exact:0,scopeTop8Exact:0,scopeTargetJointTop8:0,families:{},rows:[]};
 for(let [fam,t,q,rs] of cases){
  let em=features(t).map(k=>emission(k,model.weights)),quantity=at(t,"quantity",q),gold=rs.map(([r,s])=>at(t,r,s)),required=[quantity,...gold],set=tags=>new Set(spans(tags).map(J)),exact=(tags,req)=>{let s=set(tags);return req.every(r=>s.has(J(r)));};
  let free=paths(em,[],1),anchored=paths(em,[quantity],8),forced=paths(em,required,1);
  assert(free.length&&anchored.length&&forced.length,"path");
  for(let [p,anc] of [[free,[]],[anchored,[quantity]],[forced,required]]){assert(Math.abs(p[0].score-backward(em,anc))<1e-8,"backward");summary.backwardScoreMatches++;}
  for(let p of [...free,...anchored,...forced])for(let [r,a,b] of spans(p.tags)){assert(a>=0&&a<b&&b<=cp(t).length,"span");summary.validSpanChecks++;}
  assert(exact(forced[0].tags,required),"forced roles");summary.allAnchoredRolesPresent++;
  let target=gold.filter(x=>["subject","reference"].includes(x[0])),scope=gold.filter(x=>["guard","speaker","question","hypothesis","negation","uncertainty"].includes(x[0]));
  let flags={freeQ:exact(free[0].tags,[quantity]),freeAll:exact(free[0].tags,required),top1All:exact(anchored[0].tags,required),top8All:anchored.some(p=>exact(p.tags,required)),top1Target:exact(anchored[0].tags,target),top8Target:anchored.some(p=>exact(p.tags,target))};
  summary.unconstrainedQuantityExact+=+flags.freeQ;summary.unconstrainedAllSpecifiedRolesExact+=+flags.freeAll;summary.quantityAnchoredTop1AllRoles+=+flags.top1All;summary.quantityAnchoredTop8AnyAllRoles+=+flags.top8All;summary.quantityAnchoredTop1Target+=+flags.top1Target;summary.quantityAnchoredTop8AnyTarget+=+flags.top8Target;
  let f=summary.families[fam]??={n:0,freeQ:0,freeAll:0,top1All:0,top8All:0,top1Target:0,top8Target:0};f.n++;for(let k in flags)f[k]+=+flags[k];
  if(scope.length){summary.scopeCases++;summary.scopeTop1Exact+=+exact(anchored[0].tags,scope);summary.scopeTop8Exact+=+anchored.some(p=>exact(p.tags,scope));summary.scopeTargetJointTop8+=+anchored.some(p=>exact(p.tags,[...scope,...target]));}
  let describe=p=>spans(p.tags).map(([r,a,b])=>[r,cp(t).slice(a,b).join(""),a,b]);
  summary.rows.push({family:fam,text:t,expected:required,flags,free:describe(free[0]),anchoredTop1:describe(anchored[0]),forcedScoreGap:+(anchored[0].score-forced[0].score).toFixed(8),bestAllRank:anchored.findIndex(p=>exact(p.tags,required))+1,authority:"NONE"});
 }
 return summary;
}
const fs=require("node:fs"),crypto=require("node:crypto");
const bytes=fs.readFileSync(process.argv[2]);
if(crypto.createHash("sha256").update(bytes).digest("hex")!=="d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5")throw Error("model hash");
console.log(JSON.stringify(study(JSON.parse(bytes.toString("utf8"))),null,2));
```

## Implications and next action
Use the existing sequence component and its multi-path decode, not another parser trained on a tiny grammar. Keep gold-anchor experiments diagnostic; integrate qualified host-produced quantity anchors and candidate groups only after exact source check. Character path score is no proof of scope or completeness; force anchors only as explicit competing hypotheses, preserve unknown alternative. Next compare actual fusion outputs and source-bound host qualification in a valid local environment; if unavailable, run role-set intersection/coverage with separately qualified evidence and conditional query-local bounds. Consumer N, CR02/04/05/07. No new Codex assignment, production modification, training, merge, deployment, additional fees or admission. Researcher chose 24 authored inputs, selected role anchors, k=8 and backward score reference; no independent scientific acceptance.