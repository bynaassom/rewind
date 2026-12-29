import Foundation

enum DiskAlertLevel: String, Decodable, Equatable { case ok, warn, critical }
struct DiskAutonomy: Decodable, Equatable {
 let free_bytes: Int64, free_gb: Double, reserve_bytes: Int64, buffer_bytes: Int64, active_bytes: Int64, reclaimable_bytes: Int64, reclaimable_runs: Int
 let write_bps: Double?, autonomy_minutes: Double?, level: DiskAlertLevel, summary: String
}
struct QueueSnapshotSummary: Decodable, Equatable {
 let id:Int, created_at:Double, count:Int, available:Int, missing:Int
 func formatTimestamp(timeZone:TimeZone = .current)->String {
  let formatter=DateFormatter()
  formatter.locale=Locale(identifier:"en_US_POSIX")
  formatter.timeZone=timeZone
  formatter.dateFormat="dd/MM HH:mm:ss"
  return formatter.string(from:Date(timeIntervalSince1970:created_at))
 }
}
struct QueueRecoveryInfo: Decodable, Equatable { let count:Int, latest:QueueSnapshotSummary? }
struct DiskStatusViewData {
 let label:String, level:DiskAlertLevel, helpText:String
 static func make(disk:DiskAutonomy?,fallbackFreeGB:Double)->DiskStatusViewData {
  guard let disk else { return .init(label:String(format:"%.1f GB livres",fallbackFreeGB),level:.ok,helpText:"Espaço livre disponível") }
  let label = disk.autonomy_minutes.map { String(format:"%.1f GB · %.0f min",disk.free_gb,$0) } ?? String(format:"%.1f GB livres",disk.free_gb)
  let reclaim = disk.reclaimable_runs > 0 ? String(format:" Espaço recuperável: %.1f GB em %d gravações.",Double(disk.reclaimable_bytes)/1_073_741_824,disk.reclaimable_runs) : ""
  return .init(label:label,level:disk.level,helpText:disk.summary+reclaim)
 }
}
enum QueueRecoveryPresentation {
 static func helpText(for info:QueueRecoveryInfo?)->String {
  guard let info else{return "Recuperação da fila indisponível; carregue o estado."}
  guard info.count > 0 else{return "Nenhum backup de fila disponível."}
  guard let latest=info.latest else{return "\(info.count) backups de fila disponíveis."}
  return "\(info.count) backups de fila. Mais recente: \(latest.available)/\(latest.count) lances disponíveis · \(latest.formatTimestamp())."
 }
 static func restoreNote(restored:Int,skippedMissing:Int)->String {
  let n = restored == 1 ? "1 lance" : "\(restored) lances"
  return "Fila recuperada · \(n)" + (skippedMissing > 0 ? " (\(skippedMissing) ausente\(skippedMissing == 1 ? "" : "s"))" : "")
 }
}
