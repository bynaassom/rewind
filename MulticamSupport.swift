import Foundation

struct MulticamAngle: Equatable {
    let id: Int
    let group: Int
    let label: String
}

enum MulticamPlan {
    static func groupAngles(for clipID: Int, from angles: [MulticamAngle], availableClipIDs: Set<Int>) -> [MulticamAngle] {
        guard let selected = angles.first(where: { $0.id == clipID }) else { return [] }
        let linked = angles.filter { $0.group == selected.group && availableClipIDs.contains($0.id) }
        guard linked.count >= 2 else { return [] }
        return linked.sorted { lhs, rhs in
            if lhs.id == clipID { return true }
            if rhs.id == clipID { return false }
            return lhs.id < rhs.id
        }
    }

    static func orderedDisplay(available: [MulticamAngle], selectedIDs: [Int]) -> [MulticamAngle] {
        let byID = Dictionary(uniqueKeysWithValues: available.map { ($0.id, $0) })
        let active = selectedIDs.compactMap { byID[$0] }
        let selected = Set(selectedIDs)
        return active + available.filter { !selected.contains($0.id) }
    }

    static func reconcileSelection(_ selectedIDs: [Int], available: [MulticamAngle]) -> [Int] {
        let valid = Set(available.map(\.id))
        let retained = selectedIDs.filter { valid.contains($0) }
        return retained.isEmpty && !available.isEmpty ? available.map(\.id) : retained
    }

    static func toggle(_ id: Int, in selectedIDs: [Int]) -> [Int] {
        selectedIDs.contains(id) ? selectedIDs.filter { $0 != id } : selectedIDs + [id]
    }

    static func move(at index: Int, by delta: Int, in selectedIDs: [Int]) -> [Int] {
        let target = index + delta
        guard selectedIDs.indices.contains(index), selectedIDs.indices.contains(target) else { return selectedIDs }
        var result = selectedIDs
        result.swapAt(index, target)
        return result
    }
}

struct MulticamSequenceRequest: Equatable {
    let clipID: Int
    let angles: [Int]
    let start: Int?
    let end: Int?
    let speed: Double
    let append: Bool

    func payload() -> [String: Any]? {
        guard clipID > 0, !angles.isEmpty, angles.allSatisfy({ $0 > 0 }), [1.0, 0.5, 0.25].contains(speed) else { return nil }
        var result: [String: Any] = ["clip_id": clipID, "angles": angles, "speed": speed, "append": append]
        switch (start, end) {
        case let (s?, e?) where s >= 0 && s < e:
            result["start"] = s; result["end"] = e
        case (nil, nil): break
        default: return nil
        }
        return result
    }
}

struct MulticamBuildResult: Decodable {
    let count: Int
    let total_queue: Int
    let group_id: Int
    let clip_id: Int
    let skipped: [Int]
}

enum MulticamFeedback {
    static func message(count: Int, totalQueue: Int, skipped: Int, append: Bool) -> String {
        let base = append ? "\(count) ângulo(s) anexado(s) à fila (total: \(totalQueue))." : "Fila substituída por \(count) ângulo(s) (total: \(totalQueue))."
        return skipped > 0 ? base + " · \(skipped) ângulo(s) fora da janela" : base
    }
}
