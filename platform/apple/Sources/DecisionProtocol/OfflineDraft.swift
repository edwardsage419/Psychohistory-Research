import Foundation

public struct OfflineDraft: Decodable, Sendable {
    public struct Summary: Decodable, Sendable {
        public let conclusion: String
        public let unknowns: [String]
        public let question: String?
    }

    public struct Claim: Decodable, Identifiable, Sendable {
        public let id: String
        public let role: String
        public let value: String
        public let unit: String
        public let subject: String
        public let source: String
        public let status: String
        public let actionable: Bool
    }

    public struct Quantity: Decodable, Sendable {
        public let lower: String?
        public let upper: String?
        public let unit: String
        public let kind: String
        public let source: String
        public let horizon: String?
    }

    public struct Option: Decodable, Identifiable, Sendable {
        public let id: String
        public let label: String
        public let measurements: [String: Quantity]
        public let scores: [String: Quantity]
    }

    public struct Constraint: Decodable, Identifiable, Sendable {
        public let id: String
        public let label: String
        public let unit: String
        public let comparison: String
        public let threshold: String
        public let source: String
        public let horizon: String?

        private enum CodingKeys: String, CodingKey {
            case id, label, unit, threshold, source, horizon
            case comparison = "operator"
        }
    }

    public struct Objective: Decodable, Identifiable, Sendable {
        public let id: String
        public let label: String
        public let unit: String
        public let direction: String
    }

    public struct Question: Decodable, Sendable {
        public let field: String
        public let prompt: String
    }

    public struct Report: Decodable, Sendable {
        public struct Feasibility: Decodable, Identifiable, Sendable {
            public struct Check: Decodable, Identifiable, Sendable {
                public let constraintId: String
                public let status: String
                public let reason: String
                public var id: String { constraintId }
            }

            public let optionId: String
            public let label: String
            public let status: String
            public let checks: [Check]
            public var id: String { optionId }
        }

        public struct Method: Decodable, Identifiable, Sendable {
            public struct Details: Decodable, Sendable {
                public struct Table: Decodable, Sendable {
                    public struct Cell: Decodable, Sendable {
                        public let text: String

                        public init(from decoder: Decoder) throws {
                            let value = try decoder.singleValueContainer()
                            if let raw = try? value.decode(String.self) { text = raw }
                            else if let raw = try? value.decode(Int.self) { text = String(raw) }
                            else if let raw = try? value.decode(Double.self) { text = String(raw) }
                            else if let raw = try? value.decode(Bool.self) { text = raw ? "是" : "否" }
                            else { text = "未提供" }
                        }
                    }

                    public let title: String
                    public let columns: [String]
                    public let rows: [[Cell]]
                }

                public let summary: String
                public let tables: [Table]?
            }

            public let modelId: String
            public let title: String
            public let version: String
            public let status: String
            public let reasons: [String]
            public let result: Details?
            public var id: String { modelId }
        }

        public let inputHash: String
        public let advice: [String]
        public let risks: [String]
        public let gaps: [String]
        public let methods: [Method]
        public let feasibility: [Feasibility]
    }

    public let decisionId: String
    public let revision: Int
    public let question: String
    public let confirmed: Bool
    public let constraintsConfirmed: Bool
    public let deadline: String?
    public let intent: String?
    public let imported: Bool
    public let supplements: [String]
    public let summary: Summary?
    public let claims: [Claim]
    public let questions: [Question]
    public let options: [Option]
    public let constraints: [Constraint]
    public let objectives: [Objective]
    public let report: Report?
}
