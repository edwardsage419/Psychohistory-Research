import DecisionProtocol
import SwiftUI

struct OfflineResult: View {
    let draft: OfflineDraft
    let report: OfflineDraft.Report

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("本机分析").font(.title3.bold())
            ForEach(report.feasibility) { outcome in
                VStack(alignment: .leading, spacing: 5) {
                    Text("\(outcome.label) · \(feasibilityName(outcome.status))").font(.headline)
                    ForEach(outcome.checks) { check in
                        if let limit = draft.constraints.first(where: { $0.id == check.constraintId }) {
                            Text("\(limit.label) \(limit.comparison) \(limit.threshold) \(limit.unit)：\(check.reason)")
                            if let amount = draft.options.first(where: { $0.id == outcome.id })?.measurements[limit.id] {
                                Text("\(amount.lower ?? "未知") 至 \(amount.upper ?? "未知") \(amount.unit) · \(amount.source)")
                                    .font(.callout).foregroundStyle(.secondary)
                            }
                        }
                    }
                }
            }
            lines(report.advice)
            if !report.risks.isEmpty { lines(report.risks).foregroundStyle(.secondary) }
            if !report.gaps.isEmpty {
                DisclosureGroup("需要核实的资料") { lines(report.gaps) }
            }
            DisclosureGroup("方法与复算明细") {
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(report.methods) { method in
                        DisclosureGroup("\(method.title) · \(methodStatus(method.status))") {
                            Text("\(method.modelId) · \(method.version)").font(.caption).foregroundStyle(.secondary)
                            lines(method.reasons)
                            if let result = method.result {
                                Text(result.summary)
                                ForEach(Array((result.tables ?? []).enumerated()), id: \.offset) { table in
                                    resultTable(table.element)
                                }
                            }
                        }
                    }
                    Text("输入摘要")
                    Text(report.inputHash).font(.system(.caption, design: .monospaced)).textSelection(.enabled)
                }
                .padding(.vertical, 8)
            }
        }
    }

    private func lines(_ lines: [String]) -> some View {
        VStack(alignment: .leading, spacing: 5) {
            ForEach(Array(lines.enumerated()), id: \.offset) { Text($0.element) }
        }
    }

    private func resultTable(_ table: OfflineDraft.Report.Method.Details.Table) -> some View {
        DisclosureGroup(table.title) {
            ScrollView(.horizontal) {
                Grid(alignment: .leading, horizontalSpacing: 12, verticalSpacing: 6) {
                    GridRow {
                        ForEach(Array(table.columns.enumerated()), id: \.offset) { Text($0.element).font(.caption.bold()) }
                    }
                    ForEach(Array(table.rows.enumerated()), id: \.offset) { row in
                        GridRow {
                            ForEach(Array(row.element.enumerated()), id: \.offset) { Text($0.element.text).font(.caption) }
                        }
                    }
                }
                .textSelection(.enabled)
            }
        }
    }

    private func feasibilityName(_ status: String) -> String {
        switch status {
        case "ACCEPT": "通过所列底线"
        case "REJECT": "违反所列底线"
        default: "可行性待核实"
        }
    }

    private func methodStatus(_ status: String) -> String {
        switch status {
        case "EXECUTED": "已计算"
        case "UNSUPPORTED": "本机未覆盖"
        case "FAILED": "计算失败"
        default: "待满足适用条件"
        }
    }
}
