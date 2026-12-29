import Foundation

func check(_ value: @autoclosure () -> Bool, _ message: String) {
    if !value() { fatalError(message) }
}

@main
struct MulticamUITests {
static func main() throws {
let angles = [MulticamAngle(id: 3, group: 7, label: "C"), MulticamAngle(id: 1, group: 7, label: "A"), MulticamAngle(id: 2, group: 7, label: "B"), MulticamAngle(id: 4, group: 8, label: "D")]
check(MulticamPlan.groupAngles(for: 2, from: angles, availableClipIDs: [1, 2, 3]).map(\.id) == [2, 1, 3], "group order")
check(MulticamPlan.groupAngles(for: 4, from: angles, availableClipIDs: [4]).isEmpty, "unlinked")
check(MulticamPlan.groupAngles(for: 1, from: angles, availableClipIDs: [1, 3]).map(\.id) == [1, 3], "availability filter")
check(MulticamPlan.orderedDisplay(available: [angles[1], angles[2], angles[0]], selectedIDs: [3, 1]).map(\.id) == [3, 1, 2], "ordered display keeps active selection order then inactive availability order")
check(MulticamPlan.reconcileSelection([3, 9, 1], available: [angles[1], angles[0]]) == [3, 1], "selection reconcile")
check(MulticamPlan.reconcileSelection([9], available: [angles[1], angles[0]]) == [1, 3], "selection defaults")
check(MulticamPlan.toggle(2, in: [1, 2]) == [1] && MulticamPlan.toggle(3, in: [1]) == [1, 3], "toggle")
check(MulticamPlan.move(at: 1, by: -1, in: [1, 2, 3]) == [2, 1, 3], "move")
check(MulticamPlan.move(at: 0, by: -1, in: [1, 2]) == [1, 2] && MulticamPlan.move(at: 4, by: 1, in: [1]) == [1], "move bounds")

let request = MulticamSequenceRequest(clipID: 1, angles: [1, 2], start: 10, end: 80, speed: 0.5, append: true)
let payload = request.payload()!
check(payload["clip_id"] as? Int == 1 && payload["angles"] as? [Int] == [1, 2] && payload["start"] as? Int == 10 && payload["end"] as? Int == 80 && payload["speed"] as? Double == 0.5 && payload["append"] as? Bool == true, "trim payload")
let defaultPayload = MulticamSequenceRequest(clipID: 1, angles: [2], start: nil, end: nil, speed: 1, append: false).payload()!
check(defaultPayload.count == 4 && defaultPayload["start"] == nil && defaultPayload["end"] == nil, "default payload")
check(MulticamSequenceRequest(clipID: 1, angles: [], start: nil, end: nil, speed: 1, append: false).payload() == nil, "empty angles rejected")
check(MulticamSequenceRequest(clipID: 1, angles: [1], start: 10, end: 10, speed: 1, append: false).payload() == nil, "invalid window rejected")
check(MulticamSequenceRequest(clipID: 1, angles: [1], start: nil, end: 2, speed: 1, append: false).payload() == nil, "partial window rejected")
check(MulticamSequenceRequest(clipID: 1, angles: [1], start: nil, end: nil, speed: 2, append: false).payload() == nil, "invalid speed rejected")

let decoded = try JSONDecoder().decode(MulticamBuildResult.self, from: Data("{\"count\":2,\"total_queue\":5,\"group_id\":9,\"clip_id\":3,\"skipped\":[4]}".utf8))
check(decoded.count == 2 && decoded.total_queue == 5 && decoded.group_id == 9 && decoded.clip_id == 3 && decoded.skipped == [4], "engine response")
check(MulticamFeedback.message(count: 2, totalQueue: 2, skipped: 0, append: false).contains("substituída"), "replace feedback")
check(MulticamFeedback.message(count: 2, totalQueue: 5, skipped: 0, append: true).contains("anexado") && MulticamFeedback.message(count: 2, totalQueue: 5, skipped: 0, append: true).contains("5"), "append feedback")
check(MulticamFeedback.message(count: 2, totalQueue: 5, skipped: 1, append: true).contains("1 ângulo(s) fora da janela"), "skipped feedback")
check(!MulticamFeedback.message(count: 2, totalQueue: 2, skipped: 0, append: false).contains("fora da janela"), "no skipped feedback")
print("Multicam UI tests passed")
}
}
