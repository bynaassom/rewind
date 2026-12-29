import Foundation

func check(_ condition: @autoclosure () -> Bool, _ message: String) {
 guard condition() else { fatalError(message) }
}

@main
struct ProgramProtectionTests {
static func main() {
let idle = ProgramState(playing: false, preparing: false, queuePlayback: false, protected: true, activeClipIDs: [])
for action: ProgramAction in [.startPlayback, .mutateQueue, .deleteClips([1]), .changeOutput] {
 check(ProgramGuard.evaluate(action, state: idle) == .allow, "idle must allow \(action)")
}
for state in [
 ProgramState(playing: true, preparing: false, queuePlayback: true, protected: false, activeClipIDs: [1]),
 ProgramState(playing: false, preparing: true, queuePlayback: true, protected: false, activeClipIDs: [1])
] {
 check(ProgramGuard.evaluate(.startPlayback, state: state) == .block("Programa no ar · pare o replay antes de enviar outro"), "on-air start blocked")
 check(ProgramGuard.evaluate(.changeOutput, state: state) == .block("Pare o programa antes de alterar ou desligar a saída"), "on-air output change blocked")
 check(ProgramGuard.evaluate(.deleteClips([1]), state: state) == .block("Proteção do programa · clipe está no ar"), "active clip deletion blocked")
 check(ProgramGuard.evaluate(.deleteClips([2]), state: state) == .allow, "disjoint deletion allowed")
}
let protectedQueue = ProgramState(playing: true, preparing: false, queuePlayback: true, protected: true, activeClipIDs: [])
check(ProgramGuard.evaluate(.mutateQueue, state: protectedQueue) == .block("Proteção do programa ativa · pare o programa ou destrave para alterar a fila"), "protected queue mutation blocked")
check(ProgramGuard.evaluate(.mutateQueue, state: ProgramState(playing: true, preparing: false, queuePlayback: true, protected: false, activeClipIDs: [])) == .allow, "unlocked queue mutation allowed")
check(ProgramGuard.evaluate(.mutateQueue, state: ProgramState(playing: true, preparing: false, queuePlayback: false, protected: true, activeClipIDs: [])) == .allow, "preview permits queue mutation")
check(ProgramGuard.evaluate(.mutateQueue, state: idle) == .allow, "idle queue mutation allowed")
// A non-program clip deletion must not erase the queue origin of active playback.
var origin = ProgramOrigin()
origin.begin(queuePlayback: true, clipIDs: [10])
let activeAfterDelete = ProgramState(playing: true, preparing: false, queuePlayback: origin.queuePlayback, protected: true, activeClipIDs: origin.clipIDs)
check(ProgramGuard.evaluate(.deleteClips([20]), state: activeAfterDelete) == .allow, "off-program deletion allowed")
check(ProgramGuard.evaluate(.mutateQueue, state: activeAfterDelete) == .block("Proteção do programa ativa · pare o programa ou destrave para alterar a fila"), "queue remains protected after deletion")

// An acknowledged save while unlocked does not end playback origin; relocking protects again.
origin.begin(queuePlayback: true, clipIDs: [10])
let unlocked = ProgramState(playing: true, preparing: false, queuePlayback: origin.queuePlayback, protected: false, activeClipIDs: origin.clipIDs)
check(ProgramGuard.evaluate(.mutateQueue, state: unlocked) == .allow, "unlocked edit allowed")
let relocked = ProgramState(playing: true, preparing: false, queuePlayback: origin.queuePlayback, protected: true, activeClipIDs: origin.clipIDs)
check(ProgramGuard.evaluate(.mutateQueue, state: relocked) == .block("Proteção do programa ativa · pare o programa ou destrave para alterar a fila"), "queue protected after relocking")
// Natural completion stops on-air status but keeps the loaded item identity for resume/restart.
let finished = ProgramState(playing: false, preparing: false, queuePlayback: origin.queuePlayback, protected: true, activeClipIDs: origin.clipIDs)
check(!finished.onAir, "natural finish is off air")
check(origin.queuePlayback && origin.clipIDs == [10], "natural finish preserves loaded queue identity")
check(ProgramGuard.evaluate(.mutateQueue, state: finished) == .allow, "off-air finish permits mutation")
check(ProgramGuard.evaluate(.deleteClips([10]), state: finished) == .allow, "off-air finish permits deletion")

// Resume or restart reuses the retained loaded-item identity.
let resumed = ProgramState(playing: true, preparing: false, queuePlayback: origin.queuePlayback, protected: true, activeClipIDs: origin.clipIDs)
check(ProgramGuard.evaluate(.mutateQueue, state: resumed) == .block("Proteção do programa ativa · pare o programa ou destrave para alterar a fila"), "resume blocks queue mutation")
check(ProgramGuard.evaluate(.deleteClips([10]), state: resumed) == .block("Proteção do programa · clipe está no ar"), "restart blocks active clip deletion")

origin.end()
check(!origin.queuePlayback && origin.clipIDs.isEmpty, "stop clears queue origin and clip IDs")
check(ProgramGuard.evaluate(.mutateQueue, state: ProgramState(playing: false, preparing: false, queuePlayback: origin.queuePlayback, protected: true, activeClipIDs: [])) == .allow, "program end releases queue protection")
print("Program protection tests passed")
}
}
