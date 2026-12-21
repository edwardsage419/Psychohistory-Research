#if canImport(JavaScriptCore) && canImport(CryptoKit)
import CryptoKit
import Foundation
import JavaScriptCore

public enum OfflineCommand: Sendable {
    case start(String)
    case importState(String)
    case turn(String)
    case resolve(id: String, action: String, correction: String? = nil)
    case deadline(String)
    case option(String)
    case objective(label: String, unit: String, direction: String)
    case constraint(label: String, unit: String, comparison: String, threshold: String, source: String, horizon: String)
    case quantity(optionId: String, fieldId: String, target: String, lower: String, upper: String,
                  kind: String, source: String, horizon: String)
    case confirm(importReview: Bool)
    case analyze

    fileprivate var request: (String, [String: Any]) {
        switch self {
        case .start(let text): ("start", ["text": text])
        case .importState(let text): ("import", ["text": text])
        case .turn(let text): ("turn", ["text": text])
        case .resolve(let id, let action, let correction):
            ("resolve", ["id": id, "action": action, "correction": correction ?? ""])
        case .deadline(let text): ("deadline", ["text": text])
        case .option(let label): ("option", ["label": label])
        case .objective(let label, let unit, let direction):
            ("objective", ["label": label, "unit": unit, "direction": direction])
        case .constraint(let label, let unit, let comparison, let threshold, let source, let horizon):
            ("constraint", ["label": label, "unit": unit, "operator": comparison, "threshold": threshold,
                            "source": source, "horizon": horizon])
        case .quantity(let optionId, let fieldId, let target, let lower, let upper, let kind, let source, let horizon):
            ("quantity", ["optionId": optionId, "fieldId": fieldId, "target": target, "lower": lower, "upper": upper,
                          "kind": kind, "source": source, "horizon": horizon])
        case .confirm(let importReview): ("confirm", ["constraints": true, "context": true, "importReview": importReview])
        case .analyze: ("analyze", [:])
        }
    }
}

public struct OfflineWorkspaceError: LocalizedError {
    private let message: String

    fileprivate init(_ message: String) { self.message = message }

    public var errorDescription: String? { message }
}

public actor OfflineWorkspace {
    private struct Envelope<Value: Decodable>: Decodable {
        let ok: Bool
        let value: Value?
        let message: String?
    }

    private var context: JSContext?
    private var dispatcher: JSValue?

    public init() {}

    public func apply(_ command: OfflineCommand) throws -> OfflineDraft {
        let (operation, body) = command.request
        return try send(operation, body)
    }

    public func exportState() throws -> String {
        try send("export", [:])
    }

    private func send<Value: Decodable>(_ operation: String, _ input: [String: Any]) throws -> Value {
        try Task.checkCancellation()
        if dispatcher == nil { try load() }
        let payload = String(decoding: try JSONSerialization.data(withJSONObject: input), as: UTF8.self)
        context?.exception = nil
        guard let result = dispatcher?.call(withArguments: [operation, payload]), result.isString,
              let json = result.toString(), context?.exception == nil else {
            throw OfflineWorkspaceError("本机引擎无法完成此操作。")
        }
        let response: Envelope<Value>
        do {
            response = try DecisionWire.decoder.decode(Envelope<Value>.self, from: Data(json.utf8))
        } catch {
            throw OfflineWorkspaceError("本机引擎返回的资料无法核对。")
        }
        guard response.ok, let value = response.value else {
            throw OfflineWorkspaceError(response.message ?? "无法处理本次决策资料。")
        }
        try Task.checkCancellation()
        return value
    }

    private func load() throws {
        guard let url = Bundle.module.url(forResource: "OfflineEngine", withExtension: "js"),
              let source = try? String(contentsOf: url, encoding: .utf8), let engine = JSContext() else {
            throw OfflineWorkspaceError("无法打开随应用安装的本机引擎。")
        }
        engine.evaluateScript(source, withSourceURL: url)
        let hash: @convention(block) (String) -> String = { text in
            SHA256.hash(data: Data(text.utf8)).map { String(format: "%02x", Int($0)) }.joined()
        }
        let identifier: @convention(block) () -> String = {
            UUID().uuidString.lowercased().replacingOccurrences(of: "-", with: "")
        }
        guard engine.exception == nil,
              let module = engine.objectForKeyedSubscript("PsychohistoryOffline"),
              let factory = module.objectForKeyedSubscript("createOfflineWorkspace"),
              let command = factory.call(withArguments: [hash, identifier]), command.isObject,
              engine.exception == nil else {
            throw OfflineWorkspaceError("随应用安装的本机引擎无法启动。")
        }
        context = engine
        dispatcher = command
    }
}
#endif
