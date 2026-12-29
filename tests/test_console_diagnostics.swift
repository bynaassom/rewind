import Foundation

func check(_ condition: @autoclosure () -> Bool, _ message:String) { if !condition() { fatalError(message) } }
func disk(_ level:String,_ autonomy:String="null") throws -> DiskAutonomy {
 let json="{\"free_bytes\":26306674688,\"free_gb\":24.5,\"reserve_bytes\":2147483648,\"buffer_bytes\":0,\"active_bytes\":0,\"reclaimable_bytes\":1073741824,\"reclaimable_runs\":1,\"write_bps\":null,\"autonomy_minutes\":\(autonomy),\"level\":\"\(level)\",\"summary\":\"Disco estável\"}"
 return try JSONDecoder().decode(DiskAutonomy.self,from:Data(json.utf8))
}
@main struct DiagnosticsTests {
 static func main() throws {
 let ok=try disk("ok"), autonomous=try disk("ok","42"), warn=try disk("warn"), critical=try disk("critical")
 check(DiskStatusViewData.make(disk:ok,fallbackFreeGB:0).label=="24.5 GB livres","disk label")
 check(DiskStatusViewData.make(disk:autonomous,fallbackFreeGB:0).label=="24.5 GB · 42 min","autonomy label")
 check(DiskStatusViewData.make(disk:warn,fallbackFreeGB:0).level == .warn,"warn level")
 check(DiskStatusViewData.make(disk:critical,fallbackFreeGB:0).level == .critical,"critical level")
 check(DiskStatusViewData.make(disk:nil,fallbackFreeGB:3.2).label=="3.2 GB livres","fallback")
 check(DiskStatusViewData.make(disk:ok,fallbackFreeGB:0).helpText.contains("recuperável"),"reclaim info")
 let empty=try JSONDecoder().decode(QueueRecoveryInfo.self,from:Data("{\"count\":0,\"latest\":null}".utf8))
 let populated=try JSONDecoder().decode(QueueRecoveryInfo.self,from:Data("{\"count\":2,\"latest\":{\"id\":7,\"created_at\":1766971234.5,\"count\":3,\"available\":2,\"missing\":1,\"items\":[]}}".utf8))
 check(empty.latest == nil,"empty snapshots")
 check(populated.latest?.created_at == 1766971234.5,"real backend timestamp decoded")
 check(populated.latest?.formatTimestamp(timeZone:TimeZone(secondsFromGMT:0)!) == "29/12 01:20:34","UTC timestamp format")
 check(QueueRecoveryPresentation.helpText(for:populated).contains("2/3 lances"),"snapshot help")
 check(QueueRecoveryPresentation.helpText(for:nil).contains("indisponível"),"unavailable help")
 check(QueueRecoveryPresentation.restoreNote(restored:0,skippedMissing:0).contains("0 lances"),"zero restore")
 check(QueueRecoveryPresentation.restoreNote(restored:1,skippedMissing:0)=="Fila recuperada · 1 lance","one restore")
 check(QueueRecoveryPresentation.restoreNote(restored:3,skippedMissing:1)=="Fila recuperada · 3 lances (1 ausente)","missing restore")
 check(QueueRecoveryPresentation.restoreNote(restored:5,skippedMissing:2).contains("2 ausentes"),"plural missing")
 let locked=ProgramState(playing:true,preparing:false,queuePlayback:true,protected:true,activeClipIDs:[])
 let unlocked=ProgramState(playing:true,preparing:false,queuePlayback:true,protected:false,activeClipIDs:[])
 let stopped=ProgramState(playing:false,preparing:false,queuePlayback:true,protected:true,activeClipIDs:[])
 check(ProgramGuard.evaluate(.mutateQueue,state:locked) != .allow,"locked queue")
 check(ProgramGuard.evaluate(.mutateQueue,state:unlocked) == .allow,"unlocked queue")
 check(ProgramGuard.evaluate(.mutateQueue,state:stopped) == .allow,"stopped queue")
 print("test_console_diagnostics: OK")
 }
}
