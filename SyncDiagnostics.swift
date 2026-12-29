import Foundation

struct SyncDiagnosisCache: Equatable {
 let captureKey:String, diagnosis:SyncDiagnosisSummary
 func visible(for key:String, live:Bool)->SyncDiagnosisSummary? { live && key == captureKey ? diagnosis : nil }
 static func accepting(_ diagnosis:SyncDiagnosisSummary, responseKey:String, currentKey:String, live:Bool)->SyncDiagnosisCache? {
  guard live && responseKey == currentKey else{return nil}
  return SyncDiagnosisCache(captureKey:responseKey,diagnosis:diagnosis)
 }
}

struct SyncCamera: Decodable, Equatable {
 let camera:String, ok:Bool, frame:Int?, peak:Double?, polarity:String?, error:String?
}
struct SyncDiagnosisSummary: Decodable, Equatable {
 let ok:Bool, offsets:[Int]?, offsets_ms:[Double]?, polarity:String?, confidence:String?, min_peak:Double, max_spread_ms:Double?, message:String, cameras:[SyncCamera]
 func lines()->[String] {
  cameras.enumerated().map { i,c in
   guard c.ok else { return "\(c.camera) · erro: \(c.error ?? "falha")" }
   let frames=offsets.flatMap { i < $0.count ? $0[i] : nil }.map { String(format:"%+d q",$0) } ?? "—"
   let ms=offsets_ms.flatMap { i < $0.count ? $0[i] : nil }.map { String(format:"%+.1f ms",$0) } ?? "—"
   return "\(c.camera) · \(frames) · \(ms) · confiança \(confidence ?? "—") · pico \(String(format:"%.1f",c.peak ?? 0)) · \(c.polarity ?? "—")"
  } + (max_spread_ms.map { $0 > 500 ? [String(format:"Alerta · spread %.1f ms",$0)] : [] } ?? [])
 }
}
