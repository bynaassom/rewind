struct ProgramState: Equatable {
 let playing: Bool
 let preparing: Bool
 let queuePlayback: Bool
 let protected: Bool
 let activeClipIDs: Set<Int>
 var onAir: Bool { playing || preparing }
}

enum ProgramAction: Equatable {
 case startPlayback
 case mutateQueue
 case deleteClips(Set<Int>)
 case changeOutput
}

enum ProgramDecision: Equatable {
 case allow
 case block(String)
}

// Congelar changes playing to false, making onAir false (playing || preparing),
// but does not call stop/clearProgram; frozen imagery therefore does not block mutations.
struct ProgramOrigin: Equatable {
 var queuePlayback = false
 var clipIDs = Set<Int>()
 mutating func begin(queuePlayback: Bool, clipIDs: Set<Int>) {
  self.queuePlayback = queuePlayback
  self.clipIDs = clipIDs
 }
 mutating func end() {
  queuePlayback = false
  clipIDs = []
 }
}

struct ProgramGuard {
 static func evaluate(_ action: ProgramAction, state: ProgramState) -> ProgramDecision {
  switch action {
  case .startPlayback:
   return state.onAir ? .block("Programa no ar · pare o replay antes de enviar outro") : .allow
  case .changeOutput:
   return state.onAir ? .block("Pare o programa antes de alterar ou desligar a saída") : .allow
  case .deleteClips(let ids):
   return state.onAir && !ids.isDisjoint(with: state.activeClipIDs) ? .block("Proteção do programa · clipe está no ar") : .allow
  case .mutateQueue:
   return state.onAir && state.queuePlayback && state.protected ? .block("Proteção do programa ativa · pare o programa ou destrave para alterar a fila") : .allow
  }
 }
}
