import DecisionProtocol
import SwiftUI

struct OfflineInputs: View {
    let draft: OfflineDraft
    let apply: (OfflineCommand) -> Void
    @State private var deadline = ""
    @State private var option = ""
    @State private var objective = ""
    @State private var objectiveUnit = ""
    @State private var direction = "max"
    @State private var constraint = ""
    @State private var constraintUnit = ""
    @State private var threshold = ""
    @State private var comparison = "<="
    @State private var source = ""
    @State private var horizon = ""

    var body: some View {
        DisclosureGroup("查看或补充计算条件") {
            VStack(alignment: .leading, spacing: 16) {
                if let intent = draft.intent { Text(intent) }
                VStack(alignment: .leading, spacing: 6) {
                    Text("时限").font(.headline)
                    Text(draft.deadline ?? "待确认")
                    TextField("最晚决定时间，也可填无固定期限", text: $deadline)
                    Button("填写时限") { apply(.deadline(deadline)) }.disabled(deadline.isEmpty)
                }
                VStack(alignment: .leading, spacing: 6) {
                    Text("可选行动").font(.headline)
                    ForEach(draft.options) { Text($0.label) }
                    TextField("方案名称", text: $option)
                    Button("添加方案") { apply(.option(option)) }.disabled(option.isEmpty)
                }
                VStack(alignment: .leading, spacing: 6) {
                    Text("比较目标").font(.headline)
                    ForEach(draft.objectives) { objective in
                        Text("\(objective.label) · \(objective.unit) · \(objective.direction == "max" ? "越高越好" : "越低越好")")
                    }
                    TextField("想比较的结果", text: $objective)
                    TextField("单位或明确的刻度", text: $objectiveUnit)
                    Picker("比较方向", selection: $direction) {
                        Text("越高越好").tag("max")
                        Text("越低越好").tag("min")
                    }
                    Button("添加目标") { apply(.objective(label: objective, unit: objectiveUnit, direction: direction)) }
                        .disabled(objective.isEmpty || objectiveUnit.isEmpty)
                }
                DisclosureGroup("硬约束") {
                    VStack(alignment: .leading, spacing: 6) {
                        ForEach(draft.constraints) { item in
                            Text("\(item.label) \(item.comparison) \(item.threshold) \(item.unit)")
                            if let horizon = item.horizon { Text("时域：\(horizon)").font(.footnote) }
                            Text(item.source).font(.footnote).foregroundStyle(.secondary).textSelection(.enabled)
                        }
                        TextField("硬约束名称", text: $constraint)
                        TextField("单位（例如元/月）", text: $constraintUnit)
                        Picker("阈值方向", selection: $comparison) {
                            Text("最多 ≤").tag("<=")
                            Text("小于 <").tag("<")
                            Text("至少 ≥").tag(">=")
                            Text("大于 >").tag(">")
                        }
                        TextField("阈值", text: $threshold)
                        TextField("依据", text: $source)
                        TextField("适用时域（选填）", text: $horizon)
                        Button("添加硬约束") {
                            apply(.constraint(label: constraint, unit: constraintUnit, comparison: comparison,
                                              threshold: threshold, source: source, horizon: horizon))
                        }
                        .disabled([constraint, constraintUnit, threshold, source].contains(where: \.isEmpty))
                    }
                }
                if !draft.options.isEmpty && (!draft.constraints.isEmpty || !draft.objectives.isEmpty) {
                    OfflineQuantityEditor(draft: draft, apply: apply)
                }
            }
            .textFieldStyle(.roundedBorder)
            .padding(.vertical, 8)
        }
    }
}

private struct OfflineQuantityEditor: View {
    private struct Field: Identifiable {
        let key: String
        let label: String
        let unit: String
        let target: String
        var id: String { "\(target):\(key)" }
    }

    let draft: OfflineDraft
    let apply: (OfflineCommand) -> Void
    @State private var optionId = ""
    @State private var fieldId = ""
    @State private var lower = ""
    @State private var upper = ""
    @State private var kind = "fact"
    @State private var source = ""
    @State private var horizon = ""

    private var fields: [Field] {
        draft.constraints.map { Field(key: $0.id, label: "底线 · \($0.label)", unit: $0.unit, target: "measurements") }
        + draft.objectives.map { Field(key: $0.id, label: "目标 · \($0.label)", unit: $0.unit, target: "scores") }
    }

    private var selectedField: Field? { fields.first { $0.id == fieldId } }

    var body: some View {
        DisclosureGroup("各方案的数值与依据") {
            VStack(alignment: .leading, spacing: 6) {
                Picker("方案", selection: $optionId) {
                    Text("请选择").tag("")
                    ForEach(draft.options) { Text($0.label).tag($0.id) }
                }
                Picker("比较字段", selection: $fieldId) {
                    Text("请选择").tag("")
                    ForEach(fields) { Text($0.label).tag($0.id) }
                }
                if !optionId.isEmpty, let field = selectedField {
                    Text("单位：\(field.unit)").foregroundStyle(.secondary)
                    Picker("资料类型", selection: $kind) {
                        Text("已掌握的事实").tag("fact")
                        Text("估计").tag("estimate")
                        Text("情景假设").tag("assumption")
                        Text("虚构示例").tag("synthetic")
                        Text("未知").tag("unknown")
                    }
                    if kind != "unknown" {
                        TextField("下界（单点请填两个相同值）", text: $lower)
                        TextField("上界", text: $upper)
                        TextField("来源或估计依据", text: $source)
                        TextField("观测时域（选填）", text: $horizon)
                    }
                    Button("采用此条资料") {
                        let known = kind != "unknown"
                        apply(.quantity(optionId: optionId, fieldId: field.key, target: field.target,
                                        lower: known ? lower : "", upper: known ? upper : "", kind: kind,
                                        source: known ? source : "", horizon: known ? horizon : ""))
                    }
                    .disabled(kind != "unknown" && ((lower.isEmpty && upper.isEmpty) || source.isEmpty))
                }
            }
            .padding(.vertical, 8)
        }
        .onChange(of: optionId) { _, _ in loadQuantity() }
        .onChange(of: fieldId) { _, _ in loadQuantity() }
        .onChange(of: draft.revision) { _, _ in loadQuantity() }
    }

    private func loadQuantity() {
        let option = draft.options.first { $0.id == optionId }
        let value = selectedField.flatMap { field in
            field.target == "scores" ? option?.scores[field.key] : option?.measurements[field.key]
        }
        lower = value?.lower ?? ""
        upper = value?.upper ?? ""
        source = value?.source ?? ""
        horizon = value?.horizon ?? ""
        kind = value?.kind ?? "fact"
    }
}
