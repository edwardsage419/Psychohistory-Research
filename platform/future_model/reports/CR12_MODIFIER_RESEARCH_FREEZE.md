# CR12 · 定语排序研究复算冻结

2026-11-30 UTC。冻结作者研究提交 `09709298271668e4685ad60537c38331af671566`。在干净分离检出中排除独立留出，用 CR01 固定的公开 UD GSD 来源及其许可、README 和逐文件哈希。拟合、校准和开发分区为 3205、792 和 500 句。额外五折复算使用公开训练集，字符基础模型曾用到这一语料。 [五折复算](CR03_MODIFIER_ROTATING_FOLDS.md) [公开数据审计](CR01_UD_MODIFIERS.md)

| 复算脚本 | 与先前回执逐字节相同的 SHA-256 |
| --- | --- |
| `compare_cr03_modifier_pairwise.py` | `85d40f3c145f0b313c10c13a114d658a569416fb839f361c47c2b668e706b5e7` |
| `compare_cr03_modifier_proposal_budgets.py` | `ca35d638a79d69761b9f4a085c724bfe285fb2b3c3a92f49038c04273d7d370f` |
| `compare_cr03_modifier_rotating_folds.py` | `862c421c7105dc35e9d653755b58516a86c426ce0f597955c76eae3953dffac3` |
| `diagnose_cr06_modifier_budget_transfer.py` | `306341dc9ae12450244ef7d2b822ab3532a63a505325218d4c1a1181cbe20504` |
| `diagnose_cr06_modifier_tree_overlay.py` | `e8c5c7cc42f55ee933abefd356969417d418aa756ac3f19ddc3a29d9148af7c9` |
| `diagnose_cr06_modifier_tree_selection.py` | `1cea2f9e99e3e12fb9acd8c94222210cc30045cd69d4801fc4e7773992dd61f3` |
| `diagnose_cr06_modifier_lattice_transfer.py` | `b164983036684225f783f31d6aadcf7f66efe266100cbbaf7988110e3088b155` |
| `diagnose_cr06_modifier_path_mix.py --calibration-only` | `ad7191e811b94b575c70c801bb3ed51a29539ea01e6b37a720f6394c19274cac` |
| `diagnose_cr06_modifier_path_mix.py` | `7978fc7ddd499e3769246deeaecb1f39822d0f2719beaf345b8259eef5e5fd37` |

字符成对排序在相同提议数下将从句命中由 29 条增至 36 条，将名词命中由 606 条增至 641 条。保留原根并拒绝成环改动后，500 棵树全部有效，精确端点依存边由原树的 4840 条增至 4921 条，同预算旧重排为 4878 条。直接写入成对候选会破坏 33 棵树。词格保留独有候选，固定比例混合未通过校准。保留字符成对排序作为作者候选。 [提议预算](CR03_MODIFIER_PROPOSAL_BUDGETS.md) [保树](CR06_MODIFIER_TREE_SELECTION.md) [词格混合](CR06_MODIFIER_PATH_MIX.md)

复算时，字符、词格和运行时语义模型 SHA-256 分别为 `61d50691a7d9aa11f1c66c1a7bdaa70b95d1ee0bd6e7c38a6e0494e13de0e33b`、`9fcc97e4c2eece5a697cbac537025d3697eec802c4dd6ceb08638aa2e5ebf43c` 和 `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5`。运行时语义模型继续使用上次冻结配置。1397 项 Python 测试、11 个子测试及 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。独立评价、正式准入及 Apple 真机验证待完成。新增费用为零。 [运行时冻结](CR12_NAMED_ROUTE_SOURCE_FREEZE.md)
