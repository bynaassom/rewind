import Foundation

func expect(_ value: @autoclosure () -> Bool, _ message: String) { if !value() { fatalError(message) } }

@main struct HighlightsUITests {
 static func main() throws {
  let tagged = HighlightTagPayload.make(ids: [3, 4], athlete: "  João  ", highlight: true)!
  expect(tagged["athlete"] as? String == "João", "trim unicode athlete")
  expect(tagged["highlight"] as? Bool == true, "highlight flag")
  expect(HighlightTagPayload.make(ids: [], athlete: "x") == nil, "empty ids must be rejected")
  expect(HighlightTagPayload.make(ids: [1]) == nil, "empty tag operation must be rejected")
  expect(HighlightTagPayload.make(ids: [1], athlete: "  ")?["athlete"] as? String == "", "explicit athlete clear")
  expect((HighlightTagPayload.make(ids: [1], athlete: String(repeating: "é", count: 100))?["athlete"] as? String)?.count == 80, "athlete limit")
  let filter = HighlightBuildFilter(fight: 2, round: 3, athlete: "João", onlyHighlights: false, speed: 0.5, append: true)
  let payload = filter.payload()
  expect(payload["fight"] as? Int == 2 && payload["round"] as? Int == 3, "build fight/round")
  expect(payload["athlete"] as? String == "João" && payload["only_highlights"] as? Bool == false, "build athlete/flag")
  expect(payload["speed"] as? Double == 0.5 && payload["append"] as? Bool == true, "build speed/append")
  let json = "{\"count\":2,\"total_queue\":5,\"fight_id\":2,\"round_number\":3,\"athlete\":\"João\"}".data(using: .utf8)!
  let response = try JSONDecoder().decode(HighlightBuildResult.self, from: json)
  expect(response.count == 2 && response.total_queue == 5 && response.athlete == "João", "engine response decode")
  let fights = [HighlightFight(id: 2, rounds: [1, 2, 3]), HighlightFight(id: 7, rounds: [1])]
  expect(HighlightBuildFilter.reconcile(filter, fights: fights, athletes: ["João"]).fight == 2, "valid fight retained")
  let allFights = HighlightBuildFilter.reconcile(HighlightBuildFilter(fight: nil, round: 3, athlete: "João", onlyHighlights: true, speed: 1, append: false), fights: fights, athletes: ["João"])
  expect(allFights.fight == nil && allFights.round == nil, "nil fight preserved and round cleared")
  let switched = HighlightBuildFilter.reconcile(filter, fights: fights, athletes: ["João"], previousFight: 7)
  expect(switched.round == nil, "orphan round cleared after fight switch")
  let vanished = HighlightBuildFilter.reconcile(HighlightBuildFilter(fight: 99, round: 4, athlete: "Sumida", onlyHighlights: true, speed: 1, append: false), fights: [HighlightFight(id: 7, rounds: [1])], athletes: ["João"])
  expect(vanished.fight == nil && vanished.round == nil && vanished.athlete == nil, "removed fight becomes all fights")
  let mixed = [(id: 1, highlight: Optional(true)), (id: 2, highlight: Optional(false))]
  expect(HighlightTagPayload.nextHighlightState(clips: mixed, ids: [1, 2]), "mixed selection turns highlights on")
  expect(!HighlightTagPayload.nextHighlightState(clips: mixed, ids: [1]), "all highlighted turns off")
  expect(HighlightTagPayload.nextHighlightState(clips: mixed, ids: [2]), "none highlighted turns on")
  expect(HighlightFeedback.message(count: 2, totalQueue: 2) == "2 destaque(s) na fila.", "replace feedback")
  expect(HighlightFeedback.message(count: 2, totalQueue: 5, append: true) == "2 destaque(s) anexado(s) à fila (total: 5).", "append feedback")
  expect(HighlightFeedback.message(count: 40, totalQueue: 40, append: true) == "40 destaque(s) anexado(s) à fila (total: 40).", "40 is not truncated")
  expect(HighlightFeedback.message(count: 0, totalQueue: 0) == "Nenhum clipe correspondeu ao filtro de destaques.", "empty feedback")
  print("Highlights UI tests passed")
 }
}
