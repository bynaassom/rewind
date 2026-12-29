import Foundation

func expect(_ condition: @autoclosure () -> Bool, _ message: String) {
    guard condition() else { fputs("FAIL: \(message)\n", stderr); exit(1) }
}

struct PreviewPOIResponse: Decodable { let id: Int }

@main
struct SoloOperatorTests {
    static func main() throws {
        let response = try JSONDecoder().decode(PreviewPOIResponse.self, from: Data(#"{"id":42}"#.utf8))
        expect(response.id == 42, "preview_poi JSON response should decode the persisted clip ID")

        expect(SoloOperator.planAfterMark(soloMode: false, clipID: response.id, hasClip: true,
                                          state: SoloQueueState(onAir: false, busy: false, queuedIDs: [])) == .doNotEnqueue("Modo Solo desligado"),
               "legacy mode must not auto-enqueue")
        let enqueued = SoloOperator.queueAfterMark(currentIDs: [], soloMode: true, clipID: response.id,
                                                    hasClip: true, onAir: false, busy: false)
        expect(enqueued == [42], "decoded preview_poi ID should flow through planning into the queue")
        expect(SoloOperator.queueAfterMark(currentIDs: [42], soloMode: true, clipID: response.id,
                                           hasClip: true, onAir: false, busy: false) == [42],
               "already queued clip must not enqueue twice")
        expect(SoloOperator.queueAfterMark(currentIDs: [], soloMode: true, clipID: response.id,
                                           hasClip: true, onAir: true, busy: false).isEmpty,
               "on-air must preserve the current queue")
        expect(SoloOperator.queueAfterMark(currentIDs: [], soloMode: true, clipID: response.id,
                                           hasClip: true, onAir: false, busy: true).isEmpty,
               "busy must preserve the current queue")
        expect(SoloOperator.queueAfterMark(currentIDs: [7], soloMode: false, clipID: response.id,
                                           hasClip: true, onAir: false, busy: false) == [7],
               "legacy mode must preserve the current queue")
        expect(SoloOperator.queueAfterMark(currentIDs: [], soloMode: true, clipID: nil,
                                           hasClip: true, onAir: false, busy: false).isEmpty,
               "missing ID must not enqueue")
        expect(SoloOperator.queueAfterMark(currentIDs: [], soloMode: true, clipID: 0,
                                           hasClip: true, onAir: false, busy: false).isEmpty,
               "invalid ID must not enqueue")
        expect(SoloOperator.queueAfterMark(currentIDs: [], soloMode: true, clipID: response.id,
                                           hasClip: false, onAir: false, busy: false).isEmpty,
               "missing clip must not enqueue")
        print("PASS: preview_poi response decoding and solo queue flow")
    }
}
