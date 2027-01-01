import Foundation
import XCTest
@testable import DecisionProtocol

final class LocalDecisionTests: XCTestCase {
    func testAnswerBindsQuestionAndVersion() throws {
        let data = Data(#"{"version":"cg12/1","session":"one","revision":2,"question":"current","trial":{"status":"UNKNOWN"}}"#.utf8)
        let state = try DecisionWire.decoder.decode(LocalDecisionResponse.self, from: data)
        XCTAssertTrue(state.supported)
        let answer = LocalDecisionRequest(.answer, from: state, text: "三小时")
        let object = try JSONSerialization.jsonObject(with: DecisionWire.encoder.encode(answer))
        let body = try XCTUnwrap(object as? [String:Any])
        XCTAssertEqual(body["revision"] as? Int, 2)
        XCTAssertEqual(body["question"] as? String, "current")
        XCTAssertEqual(body["confirm"] as? Bool, false)
    }
}

extension LocalDecisionTests {
    func testComparisonDelta() throws {
        let json = #"{"version":"cg12/1","engine":"cg13/1","trial":{"status":"OPTIONS","differences":[{"origin":0,"target":1,"give_up":["X"],"gain":["Z"],"extra_cents":{"A":-6000,"B":4000},"extra_minutes":60}]}}"#
        let response = try DecisionWire.decoder.decode(LocalDecisionResponse.self, from: Data(json.utf8))
        XCTAssertEqual(response.engine, "cg13/1")
        let change = try XCTUnwrap(response.trial?.differences?.first)
        XCTAssertEqual(change.extraCents["A"], -6000)
        XCTAssertEqual(change.extraMinutes, 60)
    }
}
