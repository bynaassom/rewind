import Foundation

struct HighlightTagPayload {
    static func nextHighlightState(clips: [(id: Int, highlight: Bool?)], ids: [Int]) -> Bool {
        guard !ids.isEmpty else { return true }
        return !ids.allSatisfy { id in clips.first(where: { $0.id == id })?.highlight == true }
    }

    static func make(ids: [Int], athlete: String? = nil, highlight: Bool? = nil) -> [String: Any]? {
        let cleanAthlete = athlete.map { String($0.trimmingCharacters(in: .whitespacesAndNewlines).prefix(80)) }
        guard !ids.isEmpty, cleanAthlete != nil || highlight != nil else { return nil }
        var result: [String: Any] = ["ids": ids]
        if let cleanAthlete { result["athlete"] = cleanAthlete }
        if let highlight { result["highlight"] = highlight }
        return result
    }
}

struct HighlightFight: Equatable { let id: Int; let rounds: [Int] }

struct HighlightBuildFilter: Equatable {
    var fight: Int?
    var round: Int?
    var athlete: String?
    var onlyHighlights: Bool
    var speed: Double
    var append: Bool

    func payload() -> [String: Any] {
        ["fight": fight as Any? ?? NSNull(), "round": round as Any? ?? NSNull(),
         "athlete": athlete as Any? ?? NSNull(), "only_highlights": onlyHighlights,
         "speed": speed, "append": append]
    }

    static func reconcile(_ filter: HighlightBuildFilter, fights: [HighlightFight], athletes: [String], previousFight: Int? = nil) -> HighlightBuildFilter {
        var next = filter
        if let fight = next.fight, !fights.contains(where: { $0.id == fight }) { next.fight = nil }
        if next.fight == nil { next.round = nil }
        else if let fight = next.fight, let card = fights.first(where: { $0.id == fight }) {
            if previousFight != nil && previousFight != next.fight { next.round = nil }
            else if let round = next.round, !card.rounds.contains(round) { next.round = nil }
        }
        if let athlete = next.athlete, !athletes.contains(athlete) { next.athlete = nil }
        return next
    }
}

struct HighlightBuildResult: Decodable {
    let count: Int
    let total_queue: Int
    let fight_id: Int?
    let round_number: Int?
    let athlete: String?
}

enum HighlightFeedback {
    static func message(count: Int, totalQueue: Int, append: Bool = false) -> String {
        guard count > 0 else { return "Nenhum clipe correspondeu ao filtro de destaques." }
        return append ? "\(count) destaque(s) anexado(s) à fila (total: \(totalQueue))." : "\(count) destaque(s) na fila."
    }
}
