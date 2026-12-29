import Foundation

struct SoloQueueState: Equatable {
    let onAir: Bool
    let busy: Bool
    let queuedIDs: [Int]
}

enum SoloQueueDecision: Equatable {
    case doNotEnqueue(String)
    case enqueue
}

struct SoloReadiness: Equatable {
    let nextStep: String
    let shortcuts: String
}

enum SoloOperator {
    static let preferenceKey = "soloMode"

    static func planAfterMark(soloMode: Bool, clipID: Int?, hasClip: Bool, state: SoloQueueState) -> SoloQueueDecision {
        guard soloMode else { return .doNotEnqueue("Modo Solo desligado") }
        guard hasClip, let clipID, clipID > 0 else { return .doNotEnqueue("Clipe inválido") }
        guard !state.onAir else { return .doNotEnqueue("No ar") }
        guard !state.busy else { return .doNotEnqueue("Ocupado") }
        guard !state.queuedIDs.contains(clipID) else { return .doNotEnqueue("Já na fila") }
        return .enqueue
    }

    static func queueAfterMark(currentIDs: [Int], soloMode: Bool, clipID: Int?, hasClip: Bool, onAir: Bool, busy: Bool) -> [Int] {
        let decision = planAfterMark(soloMode: soloMode, clipID: clipID, hasClip: hasClip,
                                     state: SoloQueueState(onAir: onAir, busy: busy, queuedIDs: currentIDs))
        guard decision == .enqueue, let clipID else { return currentIDs }
        return currentIDs + [clipID]
    }

    static func readiness(soloMode: Bool, hasSelection: Bool, isQueued: Bool, onAir: Bool, busy: Bool) -> SoloReadiness {
        let next: String
        if onAir { next = "No ar" }
        else if busy { next = "Aguarde" }
        else if !hasSelection { next = "Marcar" }
        else if !isQueued { next = "Enfileirar" }
        else { next = "Fila pronta" }
        return SoloReadiness(nextStep: soloMode ? next : "Modo Solo desligado", shortcuts: "⌥1/2/3 · POI 5/10/15 s   ⌘↩ · enviar trecho")
    }
}
