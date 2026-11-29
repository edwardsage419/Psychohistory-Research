import DecisionProtocol
import SwiftUI
import UniformTypeIdentifiers

@MainActor
struct OfflineDecisionScreen: View {
    @Environment(\.scenePhase) private var scenePhase
    @State private var workspace = OfflineWorkspace()
    @State private var draft: OfflineDraft?
    @State private var input = ""
    @State private var request: Task<Void, Never>?
    @State private var failure: String?
    @State private var confirmConstraints = false
    @State private var confirmContext = false
    @State private var importReview = false
    @State private var reviewData: String?
    @State private var importing = false
    @State private var exporting = false
    @State private var outgoingFile: OfflineDecisionFile?

    var body: some View {
        NavigationStack {
            if scenePhase == .active {
                ScrollView {
                    VStack(alignment: .leading, spacing: 18) {
                        if let draft { decision(draft) } else { introduction }
                        if request != nil { ProgressView("正在处理决策资料…") }
                        if let failure { Text(failure).foregroundStyle(.red).accessibilityAddTraits(.updatesFrequently) }
                    }
                    .frame(maxWidth: 680, alignment: .leading)
                    .padding(24)
                    .frame(maxWidth: .infinity)
                }
                .navigationTitle("本机决策")
                .toolbar {
                    if draft != nil {
                        Button("导出草稿") { readDraftForExport() }.disabled(request != nil)
                        Button("清除草稿") { reset() }
                    }
                }
            } else {
                Text("本机决策内容已隐藏")
            }
        }
        .onChange(of: scenePhase) { _, phase in
            if phase == .background { reset() }
        }
        .fileImporter(isPresented: $importing, allowedContentTypes: [.json], onCompletion: importDraft)
        .fileExporter(isPresented: $exporting, document: outgoingFile, contentType: .json,
                      defaultFilename: "psychohistory-draft") { result in
            outgoingFile = nil
            if case .failure(let error) = result { failure = error.localizedDescription }
        }
    }

    private var introduction: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("你正在考虑什么？").font(.title2.bold())
            Text("写下可选行动、最在意的结果和不能突破的底线。可以接着补充原文或逐项核对。")
                .foregroundStyle(.secondary)
            inputField(prompt: "描述你的选择", button: "开始") { perform(.start(input), clearInput: true) }
            Button("导入决策草稿") { importing = true }.disabled(request != nil)
            Text("本机分析可以断网运行。覆盖有限时会提示待确认项。切到后台会清除内存中的草稿。")
                .font(.footnote).foregroundStyle(.secondary)
        }
    }

    private func decision(_ draft: OfflineDraft) -> some View {
        VStack(alignment: .leading, spacing: 18) {
            Text(draft.question).font(.title3.bold()).textSelection(.enabled)
            if let summary = draft.summary {
                Text(summary.conclusion)
                if let question = summary.question, !draft.confirmed { Text(question).font(.headline) }
                if !summary.unknowns.isEmpty && draft.report == nil {
                    DisclosureGroup("待核实的资料") {
                        ForEach(Array(summary.unknowns.enumerated()), id: \.offset) { Text($0.element) }
                    }
                }
            }
            inputField(prompt: "补充或修正原文", button: "检查补充") { perform(.turn(input), clearInput: true) }
            let pending = draft.claims.filter { $0.status == "PROVISIONAL" }
            if !pending.isEmpty {
                Text("核对原文线索").font(.headline)
                ForEach(pending) { claim in
                    OfflineClaimReview(claim: claim, apply: apply)
                }
            }
            history(draft)
            OfflineInputs(draft: draft, apply: apply)
                .id(draft.decisionId)
            if let report = draft.report {
                OfflineResult(draft: draft, report: report)
            } else if draft.confirmed {
                Button("本机计算") { perform(.analyze) }.buttonStyle(.borderedProminent)
            } else {
                confirmation(draft, hasPending: !pending.isEmpty)
            }
        }
        .disabled(request != nil)
    }

    @ViewBuilder private func history(_ draft: OfflineDraft) -> some View {
        let resolved = draft.claims.filter { $0.status != "PROVISIONAL" }
        if !resolved.isEmpty || !draft.supplements.isEmpty {
            DisclosureGroup("原文补充与已核对线索") {
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(Array(draft.supplements.enumerated()), id: \.offset) { Text($0.element).textSelection(.enabled) }
                    ForEach(resolved) { claim in
                        Text("\(claim.value) · \(reviewStatus(claim.status))").font(.callout.bold())
                        Text(claim.source).font(.callout).foregroundStyle(.secondary).textSelection(.enabled)
                    }
                }
            }
        }
    }

    private func reviewStatus(_ status: String) -> String {
        switch status {
        case "USER_CONFIRMED": "已采用"
        case "SUPERSEDED": "已修订"
        default: "已略过"
        }
    }

    private func inputField(prompt: String, button: String, submit: @escaping () -> Void) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            TextField(prompt, text: $input, axis: .vertical)
                .textFieldStyle(.roundedBorder).lineLimit(3...8)
            Button(button, action: submit).buttonStyle(.borderedProminent)
                .disabled(request != nil || input.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || input.unicodeScalars.count > 6000)
        }
    }

    private func confirmation(_ draft: OfflineDraft, hasPending: Bool) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("核对计算范围").font(.headline)
            ForEach(Array(draft.questions.filter { $0.field != "confirmed" && $0.field != "constraints" }.enumerated()), id: \.offset) { row in
                Text(row.element.prompt).foregroundStyle(.secondary)
            }
            if draft.imported {
                if let reviewData {
                    DisclosureGroup("查看完整交换资料") {
                        Text(reviewData).font(.system(.caption, design: .monospaced)).textSelection(.enabled)
                    }
                    Toggle("已核对交换文件中的情景、权重及时间范围", isOn: $importReview)
                } else {
                    Button("读取完整交换资料") { loadImportReview() }
                }
            }
            Toggle("已核对所列硬约束（空白表示无硬约束）", isOn: $confirmConstraints)
            Toggle("已核对方案、目标、时限及各项依据", isOn: $confirmContext)
            Button("确认资料") { perform(.confirm(importReview: importReview)) }
                .buttonStyle(.borderedProminent)
                .disabled(hasPending || !confirmConstraints || !confirmContext || (draft.imported && !importReview))
        }
    }

    private func apply(_ command: OfflineCommand) { perform(command) }

    private func perform(_ command: OfflineCommand, clearInput: Bool = false) {
        run { current in
            let next = try await current.apply(command)
            try Task.checkCancellation()
            if draft?.decisionId != next.decisionId || draft?.revision != next.revision {
                confirmContext = false
                confirmConstraints = false
                importReview = false
                reviewData = nil
            }
            draft = next
            if clearInput { input = "" }
        }
    }

    private func loadImportReview() {
        run { current in
            let value = try await current.exportState()
            try Task.checkCancellation()
            reviewData = value
        }
    }

    private func readDraftForExport() {
        run { current in
            let value = try await current.exportState()
            try Task.checkCancellation()
            outgoingFile = OfflineDecisionFile(data: Data(value.utf8))
            exporting = true
        }
    }

    private func importDraft(_ result: Result<URL, Error>) {
        do {
            let url = try result.get()
            let scoped = url.startAccessingSecurityScopedResource()
            defer { if scoped { url.stopAccessingSecurityScopedResource() } }
            let metadata = try url.resourceValues(forKeys: [.isRegularFileKey])
            guard metadata.isRegularFile == true else { throw CocoaError(.fileReadCorruptFile) }
            let file = try FileHandle(forReadingFrom: url)
            defer { try? file.close() }
            let maxBytes = 16 * 1024 * 1024
            let bytes = try file.read(upToCount: maxBytes + 1) ?? Data()
            guard bytes.count <= maxBytes, let text = String(data: bytes, encoding: .utf8) else {
                failure = "请导入 16 MB 以内的 UTF-8 决策 JSON 文件。"
                return
            }
            perform(.importState(text), clearInput: true)
        } catch {
            failure = error.localizedDescription
        }
    }

    private func run(_ operation: @escaping (OfflineWorkspace) async throws -> Void) {
        guard request == nil else { return }
        let current = workspace
        failure = nil
        request = Task {
            defer { if workspace === current { request = nil } }
            do { try await operation(current) }
            catch { if workspace === current && !Task.isCancelled { failure = error.localizedDescription } }
        }
    }

    private func reset() {
        request?.cancel()
        request = nil
        workspace = OfflineWorkspace()
        draft = nil
        input = ""
        failure = nil
        reviewData = nil
        confirmContext = false
        confirmConstraints = false
        importReview = false
        importing = false
        exporting = false
        outgoingFile = nil
    }
}

private struct OfflineDecisionFile: FileDocument {
    static let readableContentTypes: [UTType] = [.json]
    let data: Data

    init(data: Data) { self.data = data }

    init(configuration: ReadConfiguration) throws {
        guard let data = configuration.file.regularFileContents else { throw CocoaError(.fileReadCorruptFile) }
        self.data = data
    }

    func fileWrapper(configuration: WriteConfiguration) throws -> FileWrapper {
        FileWrapper(regularFileWithContents: data)
    }
}

private struct OfflineClaimReview: View {
    let claim: OfflineDraft.Claim
    let apply: (OfflineCommand) -> Void
    @State private var correcting = false
    @State private var correction = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(claim.value).font(.headline)
            if !claim.subject.isEmpty || !claim.unit.isEmpty {
                Text([claim.subject, claim.unit].filter { !$0.isEmpty }.joined(separator: " · "))
            }
            Text(claim.source).font(.callout).foregroundStyle(.secondary).textSelection(.enabled)
            if correcting {
                TextField("填写更正内容", text: $correction).textFieldStyle(.roundedBorder)
                Button("确认更正") { apply(.resolve(id: claim.id, action: "correct", correction: correction)) }
                    .disabled(correction.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
            }
            HStack {
                if claim.actionable {
                    Button("采用") { apply(.resolve(id: claim.id, action: "accept")) }
                        .accessibilityLabel("采用：\(claim.value)")
                    Button(correcting ? "取消更正" : "更正") { correcting.toggle() }
                }
                Button("略过") { apply(.resolve(id: claim.id, action: "reject")) }
                    .accessibilityLabel("略过：\(claim.value)")
            }
            .buttonStyle(.bordered)
        }
    }
}
