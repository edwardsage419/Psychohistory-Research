import Foundation

/// Local v9 transport payload only. Never stores a token or opens a network connection.
public struct LocalDecisionRequest: Encodable {
    public enum Operation: String, Codable {
        case open, ask, turn, answer, resume, review, confirm, close, grant
        case revoke
    }
    public let op: Operation
    public let session: String?
    public let revision: Int?
    public let text: String?
    public let question: String?
    public let action: String?
    public let challenge: String?
    public let confirm: Bool
    public let name: String?
    public let eventId: String?
    public let settled: Bool?
    public let cash: Int?
    public let minutes: Int?

    public init(_ operation: Operation, from state: LocalDecisionResponse? = nil,
                text: String? = nil, action: String? = nil, name: String? = nil,
                cash: Int? = nil, minutes: Int? = nil, eventId: String? = nil,
                settled: Bool? = nil, confirm: Bool = false) {
        self.op = operation
        self.session = state?.session
        self.revision = state?.revision
        self.question = operation == .answer ? state?.question : nil
        self.challenge = operation == .confirm ? state?.review?.challenge : nil
        self.action = action
        self.confirm = confirm
        self.text = text
        self.name = name
        self.eventId = eventId
        self.settled = settled
        self.cash = cash
        self.minutes = minutes
    }
}

public struct LocalDecisionResponse: Decodable {
    public static let endpoint = "/api/v9/decisions/local"
    public struct Review: Decodable { public let action: String, challenge: String }
    public struct Trial: Decodable {
        public struct Total: Decodable {
            public let required: Int
            public let remaining: Int?
        }
        public struct Slot: Decodable {
            public let name: String, day: String
            public let start: Int, end: Int
        }
        public struct Option: Decodable {
            public let goals: [String]
            public let minutes: Int
            public let left: [String:Int]
            public let schedule: [Slot]
        }
        public struct Scenario: Decodable {
            public let state: String, status: String
            public let account: String?
            public let left: [String:Int]
            public let schedule: [Slot]
        }
        public struct Difference: Decodable {
            public let origin: Int, target: Int, extraMinutes: Int
            public let giveUp: [String], gain: [String]
            public let extraCents: [String:Int]
        }
        public struct Residual: Decodable {
            public let fixed: [String:Slot]
            public let remaining: [String]
            public let paid: [String:Payment]
            public let left: [Balance]
        }
        public let choices: [Option]?
        public let scenarios: [Scenario]?
        public let differences: [Difference]?
        public let conditions: [String:Int]?
        public let residual: Residual?
        public let sources: [String]?
        public let assumption: String?
        public let dimensions: [String: Total]?
        public let schedule: [Slot]?
        public let conflicts: [String]?
        public let status: String
        public let question: String?
        public let delta: Int?
    }
    public struct Payment: Decodable { public let name: String, cash: Int }
    public struct Balance: Decodable {
        public let day: String, account: String
        public let remaining: Int
    }
    public struct Refund: Decodable {
        public let name: String, cash: Int, eventId: String, settled: Bool
    }
    public struct Home: Decodable {
        public let refunds: [String:Refund]?
        public let saved: Trial?
        public let held: Bool
        public let actual: [String:Payment]
        public let balances: [Balance]
    }
    public let home: Home?
    public let engine: String?
    public let version: String
    public let revision: Int?
    public let session: String?
    public let question: String?
    public let review: Review?
    public let trial: Trial?
    public let authorized: Bool?
    public var supported: Bool { version == "cg12/1" }
}
