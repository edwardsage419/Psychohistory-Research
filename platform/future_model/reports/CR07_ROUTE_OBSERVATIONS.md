# CR07、CR10 · 路线观测的会话账本

以 `008b2c6274d1c369b51c45b525c32f6748f9de13` 为基线。原生 `record_destination_observation` 需显式确认当前方案、目的地、适用范围、时间和有来源的分钟区间。沿用不可变会话账本，已有有效观测时必须指定原主张更正。观测可以通过现有证据撤回入口停用。

在 `evaluate_destination_bound` 传入可选 `observation_claim_id` 时，宿主核对同方案、同范围、同原始来源和区间，且该主张须仍有效。更正后旧 ID 返回未知，撤回新值后也返回未知。现有明确确认的临时输入路径仍可单独复算。各结果继续保持无执行权限，不影响完整建议或保存门槛。

67 项回归通过。当前仅为会话账本，尚无独立于决策保存的跨会话观测存储。新增费用为零。 [实现](../src/psychohistory/decision_conversation.py) · [回归](../tests/test_decision_language_v12.py)
