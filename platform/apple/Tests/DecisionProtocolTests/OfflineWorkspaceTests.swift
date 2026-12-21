import Foundation
import XCTest
@testable import DecisionProtocol

final class OfflineWorkspaceTests: XCTestCase {
    func testOfflineProjectionDecodesExactQuantityAndCurrentReceipt() throws {
        let payload = """
        {"decision_id":"00000000000000000000000000000001","revision":8,"question":"每周最多到岗两天。",
         "confirmed":true,"constraints_confirmed":true,"deadline":"周五","imported":false,"claims":[],"questions":[],"supplements":[],
         "options":[{"id":"a","label":"甲","scores":{},"measurements":{"arrival":{"upper":"1.250","unit":"days/week","kind":"fact","source":"书面条件"}}}],
         "constraints":[{"id":"arrival","label":"到岗","unit":"days/week","operator":"<=","threshold":"2","source":"用户确认"}],
         "objectives":[],"report":{"input_hash":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
         "advice":[],"risks":[],"gaps":[],"methods":[{"model_id":"c028_interval_feasibility","title":"区间筛查",
         "status":"EXECUTED","version":"1.0.0","reasons":[],"result":{"summary":"已校验",
         "tables":[{"title":"观测值","columns":["数值","缺失"],"rows":[["1.250",null]]}]}}],
         "feasibility":[{"option_id":"a","label":"甲","status":"ACCEPT",
         "checks":[{"constraint_id":"arrival","status":"CERTAIN_PASS","reason":"全区间满足底线"}]}]}}
        """
        let draft = try DecisionWire.decoder.decode(OfflineDraft.self, from: Data(payload.utf8))
        XCTAssertEqual(draft.options.first?.measurements["arrival"]?.upper, "1.250")
        XCTAssertEqual(draft.constraints.first?.comparison, "<=")
        XCTAssertEqual(draft.report?.feasibility.first?.checks.first?.id, "arrival")
        XCTAssertEqual(draft.report?.inputHash.count, 64)
        XCTAssertEqual(draft.report?.methods.first?.result?.tables?.first?.rows.first?.map(\.text), ["1.250", "未提供"])
        XCTAssertNotNil(Bundle.module.url(forResource: "OfflineEngine", withExtension: "js"))
    }

    #if canImport(JavaScriptCore) && canImport(CryptoKit)
    func testAppleJavaScriptCoreLoadsPackagedMethodsAndRequiresReview() async throws {
        let workspace = OfflineWorkspace()
        let text = "我该留在虚构岗位甲，还是接受虚构岗位乙？每周最多到岗两天。"
        let first = try await workspace.apply(.start(text))
        XCTAssertEqual(first.question, text)
        XCTAssertEqual(first.decisionId.count, 32)
        XCTAssertTrue(first.claims.contains { $0.role == "constraint" && $0.unit == "days/week" })
        do {
            _ = try await workspace.apply(.analyze)
            XCTFail("An unconfirmed draft was analyzed.")
        } catch is OfflineWorkspaceError {}
        for item in first.claims {
            _ = try await workspace.apply(.resolve(id: item.id, action: "accept"))
        }
        _ = try await workspace.apply(.deadline("周五"))
        _ = try await workspace.apply(.objective(label: "到岗天数", unit: "days/week", direction: "min"))
        _ = try await workspace.apply(.confirm(importReview: false))
        let computed = try await workspace.apply(.analyze)
        XCTAssertEqual(computed.report?.feasibility.map(\.status), ["UNRESOLVED", "UNRESOLVED"])
        XCTAssertEqual(computed.report?.inputHash.count, 64)
        let file = try await workspace.exportState()
        let imported = try await workspace.apply(.importState(file))
        XCTAssertNotEqual(imported.decisionId, computed.decisionId)
        XCTAssertFalse(imported.confirmed)
        XCTAssertTrue(imported.imported)
        XCTAssertNil(imported.report)
    }
    #endif
}
