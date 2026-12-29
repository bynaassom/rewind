import Foundation
@main struct SyncDiagnosticTests {
 static func main() throws {
  let fixture = #"{"ok":false,"offsets":[0,16],"offsets_ms":[0.0,640.0],"polarity":"rise","confidence":null,"min_peak":34.0,"max_spread_ms":640.0,"message":"Falha na câmera C.","cameras":[{"camera":"A","ok":true,"frame":20,"peak":34.0,"polarity":"rise","error":null},{"camera":"B","ok":true,"frame":36,"peak":38.0,"polarity":"rise","error":null},{"camera":"C","ok":false,"frame":null,"peak":null,"polarity":null,"error":"segmento incompleto"}]}"#
  let value = try JSONDecoder().decode(SyncDiagnosisSummary.self, from: Data(fixture.utf8))
  precondition(value.cameras.count == 3 && value.confidence == nil)
  let lines = value.lines()
  precondition(lines[1].contains("+16 q") && lines[1].contains("+640.0 ms"))
  precondition(lines[2].contains("erro") && lines[3].contains("Alerta · spread 640.0 ms"))
  let negative = #"{"ok":true,"offsets":[0,-2],"offsets_ms":[0.0,-80.0],"polarity":"fall","confidence":"high","min_peak":75.0,"max_spread_ms":80.0,"message":"ok","cameras":[{"camera":"A","ok":true,"frame":10,"peak":75.0,"polarity":"fall","error":null},{"camera":"B","ok":true,"frame":8,"peak":80.0,"polarity":"fall","error":null}]}"#
  let second = try JSONDecoder().decode(SyncDiagnosisSummary.self, from: Data(negative.utf8))
  precondition(second.lines()[1].contains("-2 q") && second.lines()[1].contains("-80.0 ms"))
  let onA=SyncDiagnosisCache.accepting(second,responseKey:"A",currentKey:"A",live:true)!
  precondition(onA.visible(for:"A",live:true) == second)
  precondition(onA.visible(for:"A",live:false) == nil)
  precondition(onA.visible(for:"B",live:true) == nil)
  let onB=SyncDiagnosisCache.accepting(value,responseKey:"B",currentKey:"B",live:true)!
  precondition(SyncDiagnosisCache.accepting(second,responseKey:"A",currentKey:"B",live:true) == nil)
  precondition(onB.visible(for:"B",live:true) == value)
  print("sync diagnostics ok")
 }
}
