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
