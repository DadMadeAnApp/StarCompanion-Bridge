import unittest
from pathlib import Path

from telemetry import parsers

FIXTURE = Path(__file__).parent / "fixtures" / "game_sample.log"


class IterRecordsTests(unittest.TestCase):

    def test_joins_a_timestamped_continuation_into_one_record(self):
        """The real log's wrapped notifications carry a timestamp on the
        continuation line, so a timestamp alone cannot mean 'new record'."""
        lines = [
            '<2026-08-08T02:44:59.361Z> [Notice] <SHUDEvent_OnNotification> Added notification "You have joined channel \'Test Org\'.\n',
            '<2026-08-08T02:44:59.362Z> : " [2] to queue. New queue size: 1, MissionId: [00000000-0000-0000-0000-000000000000], ObjectiveId: []\n',
            "<2026-08-08T02:45:00.000Z> [Notice] <Other> next\n",
        ]
        records = list(parsers.iter_records(lines))
        self.assertEqual(len(records), 2)
        self.assertIn("You have joined", records[0])
        self.assertIn("to queue", records[0])
        self.assertIn("MissionId", records[0])

    def test_joins_a_continuation_that_has_no_timestamp(self):
        lines = [
            "<2026-08-08T02:44:59.361Z> [Notice] <BatchThing> Size:[6] State:[x]\n",
            " LocalBatch:[false] IsChildBatch:[true]\n",
            "<2026-08-08T02:45:00.000Z> [Notice] <Other> next\n",
        ]
        records = list(parsers.iter_records(lines))
        self.assertEqual(len(records), 2)
        self.assertIn("IsChildBatch", records[0])

    def test_a_record_starts_only_at_a_timestamp_and_severity(self):
        lines = ["orphan continuation with no timestamp\n"]
        self.assertEqual(list(parsers.iter_records(lines)), [])

    def test_recognises_every_bracket_prefix_the_log_emits(self):
        for prefix in ("[Notice]", "[Warn]", "[Error]", "[Trace]",
                       "[SPAM 135][Error]", "[SPAM 99][Notice]", "[CVARS]",
                       "[flow]", "[VK_INFO]", "[CGlobalGameUI::OpenLoadingScreen]"):
            line = f"<2026-08-08T02:44:59.361Z> {prefix} <Tag> body\n"
            self.assertEqual(len(list(parsers.iter_records([line]))), 1, prefix)

    def test_a_spam_line_does_not_glue_onto_the_record_before_it(self):
        lines = [
            "<2026-08-08T03:28:58.406Z> [Notice] <ObjectiveUpserted> real record\n",
            "<2026-08-08T03:29:02.041Z> [SPAM 135][Error] <Fire Simulation> Radiation Heat\n",
        ]
        records = list(parsers.iter_records(lines))
        self.assertEqual(len(records), 2)
        self.assertNotIn("Radiation Heat", records[0])


class NotificationTests(unittest.TestCase):

    def test_parses_text_and_mission_id(self):
        record = (
            '<2026-08-08T02:48:33.955Z> [Notice] <SHUDEvent_OnNotification> Added notification '
            '"Contract Accepted:  Reclusive Bounty: Sergio Lesnik | High Risk: " [6] to queue. '
            "New queue size: 1, MissionId: [e1aab39d-24d1-4ece-8cea-cf527382976c], ObjectiveId: [] "
            "[Team_CoreGameplayFeatures][Missions][Comms]"
        )
        event = parsers.parse_notification(record)
        self.assertEqual(event["text"], "Contract Accepted:  Reclusive Bounty: Sergio Lesnik | High Risk: ")
        self.assertEqual(event["missionId"], "e1aab39d-24d1-4ece-8cea-cf527382976c")

    def test_parses_a_wrapped_notification(self):
        record = (
            '<2026-08-08T02:44:59.361Z> [Notice] <SHUDEvent_OnNotification> Added notification '
            '"You have joined channel \'Aegis Redeemer : Firelance\'.\n'
            '" [4] to queue. New queue size: 1, MissionId: [00000000-0000-0000-0000-000000000000], ObjectiveId: []'
        )
        event = parsers.parse_notification(record)
        self.assertIn("Aegis Redeemer", event["text"])
        self.assertEqual(event["missionId"], "00000000-0000-0000-0000-000000000000")

    def test_returns_none_for_an_unrelated_record(self):
        self.assertIsNone(parsers.parse_notification("<2026-08-08T02:44:59.361Z> [Notice] <Other> hi"))

    def test_returns_none_for_a_malformed_notification(self):
        record = "<2026-08-08T02:44:59.361Z> [Notice] <SHUDEvent_OnNotification> Added notification but truncated"
        self.assertIsNone(parsers.parse_notification(record))

    def test_first_notifications_own_mission_id_is_not_stolen_by_a_second(self):
        """Regression for the unbounded gap between "to queue." and
        "MissionId: [...]": when the FIRST notification in an assembled
        record has no MissionId of its own before a SECOND "Added
        notification" begins, the parser must not walk past that second
        block and cross-bind the first's text to the second's mission id.
        It's fine (and correct) for this record to yield the second
        notification's own pairing instead -- what it must never do is
        report "First" text with the second's id."""
        record = (
            '<2026-08-08T02:44:59.361Z> [Notice] <SHUDEvent_OnNotification> Added notification '
            '"First" [1] to queue.\n'
            '<2026-08-08T02:44:59.362Z> [Notice] <SHUDEvent_OnNotification> Added notification '
            '"Second" [2] to queue. New queue size: 2, '
            'MissionId: [22222222-2222-2222-2222-222222222222], ObjectiveId: []'
        )
        event = parsers.parse_notification(record)
        # Must not be the cross-bound (First, Second's id) pairing.
        self.assertFalse(event is not None and event["text"] == "First")
        if event is not None:
            self.assertEqual(event["text"], "Second")
            self.assertEqual(event["missionId"], "22222222-2222-2222-2222-222222222222")

    def test_two_notifications_in_one_record_returns_the_first(self):
        record = (
            '<2026-08-08T02:44:59.361Z> [Notice] <SHUDEvent_OnNotification> Added notification '
            '"First" [1] to queue. New queue size: 1, MissionId: [11111111-1111-1111-1111-111111111111], ObjectiveId: []\n'
            '<2026-08-08T02:44:59.362Z> [Notice] <SHUDEvent_OnNotification> Added notification '
            '"Second" [2] to queue. New queue size: 2, MissionId: [22222222-2222-2222-2222-222222222222], ObjectiveId: []'
        )
        event = parsers.parse_notification(record)
        self.assertEqual(event["text"], "First")
        self.assertEqual(event["missionId"], "11111111-1111-1111-1111-111111111111")


UPSERT = (
    "<2026-08-08T02:49:20.967Z> [Notice] <ObjectiveUpserted> Received ObjectiveUpserted push "
    "message for: mission_id 94c24d22-cf1f-4e79-bdce-b35f3ee499c0 - objective_id "
    "04430bfc-cf39-c4e1-84c8-7203dacbc9a7 - state MISSION_OBJECTIVE_STATE_INPROGRESS - created 1 "
    "- flags=ShowInLog|RespectInheritedVisibility| [Team_GameServices][Missions]"
)
TEXT = (
    "<2026-08-08T02:49:53.697Z> [Notice] <CMissionLogEntry::UpdateActiveObjective> Objective "
    "updated id=04430bfc-cf39-c4e1-84c8-7203dacbc9a7, flags=ShowInLog|LocalOnlyObjective|, "
    "hidden=0, hiddenInUI=0, markerHidden=0, uiDisplay[Priority=1][Text=Go to ~mission(Location)] "
    "[Team_MissionFeatures][Missions]"
)


class ObjectiveTests(unittest.TestCase):

    def test_parses_the_upsert(self):
        event = parsers.parse_objective_upserted(UPSERT)
        self.assertEqual(event["missionId"], "94c24d22-cf1f-4e79-bdce-b35f3ee499c0")
        self.assertEqual(event["objectiveId"], "04430bfc-cf39-c4e1-84c8-7203dacbc9a7")
        self.assertEqual(event["state"], "INPROGRESS")
        self.assertTrue(event["created"])
        self.assertEqual(event["flags"], ["ShowInLog", "RespectInheritedVisibility"])

    def test_parses_the_text_line(self):
        event = parsers.parse_objective_text(TEXT)
        self.assertEqual(event["objectiveId"], "04430bfc-cf39-c4e1-84c8-7203dacbc9a7")
        self.assertEqual(event["textRaw"], "Go to ~mission(Location)")
        self.assertFalse(event["hiddenInUI"])

    def test_keeps_printf_placeholders_verbatim(self):
        record = TEXT.replace("Go to ~mission(Location)", "Waves Defeated: %ls")
        self.assertEqual(parsers.parse_objective_text(record)["textRaw"], "Waves Defeated: %ls")

    def test_join_emits_only_when_both_halves_have_arrived(self):
        table = parsers.ObjectiveTable()
        self.assertIsNone(table.ingest(UPSERT))
        event = table.ingest(TEXT)
        self.assertIsNotNone(event)
        self.assertEqual(event["missionId"], "94c24d22-cf1f-4e79-bdce-b35f3ee499c0")
        self.assertEqual(event["textRaw"], "Go to ~mission(Location)")
        self.assertEqual(event["state"], "INPROGRESS")

    def test_join_works_when_the_text_line_arrives_first(self):
        table = parsers.ObjectiveTable()
        self.assertIsNone(table.ingest(TEXT))
        self.assertIsNotNone(table.ingest(UPSERT))

    def test_hidden_is_distinct_from_hidden_in_ui(self):
        self.assertFalse(parsers.ObjectiveTable.is_visible(["Hidden", "RespectInheritedVisibility"], False))
        self.assertFalse(parsers.ObjectiveTable.is_visible(["RespectInheritedVisibility"], False))
        self.assertTrue(parsers.ObjectiveTable.is_visible(["ShowInLog"], False))
        self.assertFalse(parsers.ObjectiveTable.is_visible(["ShowInLog"], True))

    def test_invisible_objectives_are_never_emitted(self):
        table = parsers.ObjectiveTable()
        hidden_upsert = UPSERT.replace("flags=ShowInLog|", "flags=Hidden|")
        table.ingest(hidden_upsert)
        self.assertIsNone(table.ingest(TEXT.replace("flags=ShowInLog|", "flags=Hidden|")))

    def test_emitted_event_is_order_independent(self):
        table_upsert_first = parsers.ObjectiveTable()
        table_upsert_first.ingest(UPSERT)
        event_upsert_first = table_upsert_first.ingest(TEXT)

        table_text_first = parsers.ObjectiveTable()
        table_text_first.ingest(TEXT)
        event_text_first = table_text_first.ingest(UPSERT)

        self.assertIsNotNone(event_upsert_first)
        self.assertEqual(event_upsert_first, event_text_first)

    def test_hidden_in_either_half_suppresses_regardless_of_order(self):
        hidden_text = TEXT.replace("flags=ShowInLog|", "flags=Hidden|")

        table_upsert_first = parsers.ObjectiveTable()
        table_upsert_first.ingest(UPSERT)
        self.assertIsNone(table_upsert_first.ingest(hidden_text))

        table_text_first = parsers.ObjectiveTable()
        table_text_first.ingest(hidden_text)
        self.assertIsNone(table_text_first.ingest(UPSERT))

    def test_updating_a_partial_entry_moves_it_to_the_back_of_the_eviction_queue(self):
        """A half that gets re-ingested (e.g. a second upsert for the same
        objective before its text half arrives) must count as recently
        touched, not stay pinned at its original insertion position -- or a
        long-lived, frequently-updated objective gets evicted ahead of a
        newer, permanently-dead half purely because it was first seen
        earlier."""
        table = parsers.ObjectiveTable()

        # Fill the table to capacity; objective 0 is inserted first (oldest).
        for i in range(512):
            objective_id = f"{i:08x}-0000-0000-0000-000000000000"
            table.ingest(UPSERT.replace("04430bfc-cf39-c4e1-84c8-7203dacbc9a7", objective_id))
        self.assertEqual(len(table._partial), 512)

        # Re-touch objective 0 with a second upsert (still incomplete, no
        # text half yet) -- this must move it to the back of the eviction
        # queue rather than leaving it at its original, now-oldest position.
        first_id = "00000000-0000-0000-0000-000000000000"
        table.ingest(UPSERT.replace("04430bfc-cf39-c4e1-84c8-7203dacbc9a7", first_id))

        # One more new half now must evict objective 1 (the true oldest
        # after the re-touch), not objective 0.
        overflow_id = "ffffffff-0000-0000-0000-000000000000"
        table.ingest(UPSERT.replace("04430bfc-cf39-c4e1-84c8-7203dacbc9a7", overflow_id))

        self.assertIn(first_id, table._partial)
        self.assertNotIn("00000001-0000-0000-0000-000000000000", table._partial)

    def test_partial_table_is_capped_and_evicts_oldest(self):
        table = parsers.ObjectiveTable()
        for i in range(600):
            objective_id = f"{i:08x}-0000-0000-0000-000000000000"
            record = UPSERT.replace(
                "04430bfc-cf39-c4e1-84c8-7203dacbc9a7", objective_id
            )
            table.ingest(record)
        self.assertEqual(len(table._partial), 512)

        # The very first objective's upsert half was evicted, so its matching
        # text arriving now cannot complete a pair - it just starts a new one.
        evicted_id = "00000000-0000-0000-0000-000000000000"
        evicted_text = TEXT.replace(
            "04430bfc-cf39-c4e1-84c8-7203dacbc9a7", evicted_id
        )
        self.assertIsNone(table.ingest(evicted_text))


class LocationTests(unittest.TestCase):

    def test_parses_the_location_code(self):
        record = (
            "<2026-08-08T02:43:46.205Z> [Notice] <RequestLocationInventory> Player[TestPilot] "
            "requested inventory for Location[Stanton4_NewBabbage] [Team_CoreGameplayFeatures][Inventory]"
        )
        self.assertEqual(parsers.parse_location(record), {"location": "Stanton4_NewBabbage"})

    def test_does_not_emit_the_handle(self):
        record = (
            "<2026-08-08T02:43:46.205Z> [Notice] <RequestLocationInventory> Player[TestPilot] "
            "requested inventory for Location[RR_MIC_LEO] [Team_CoreGameplayFeatures][Inventory]"
        )
        self.assertNotIn("TestPilot", str(parsers.parse_location(record)))


class BuildTests(unittest.TestCase):

    def test_reads_the_build_from_the_header(self):
        header = '<2026-08-08T02:42:26.205Z> BackupNameAttachment=" Build(12344265) 07 Aug 26 (22 42 19)"'
        self.assertEqual(parsers.parse_build(header), "12344265")

    def test_returns_none_for_any_other_line(self):
        self.assertIsNone(parsers.parse_build("<2026-08-08T02:42:26.206Z> Running 64 bit version"))


class FeedRouterTests(unittest.TestCase):

    def test_routes_each_whitelisted_tag_to_its_feed(self):
        router = parsers.FeedRouter()
        router.route(UPSERT)
        (feed, event), = router.route(TEXT)
        self.assertEqual(feed, "mission")
        location = (
            "<2026-08-08T02:43:46.205Z> [Notice] <RequestLocationInventory> Player[TestPilot] "
            "requested inventory for Location[Stanton4_NewBabbage]"
        )
        self.assertEqual(router.route(location)[0][0], "context")

    def test_drops_every_unwhitelisted_tag(self):
        router = parsers.FeedRouter()
        self.assertEqual(
            router.route("<2026-08-08T02:43:46.205Z> [Notice] <OnDragInventoryItemModifyTarget> noise"),
            [],
        )

    def test_survives_the_whole_fixture_without_raising(self):
        router = parsers.FeedRouter()
        counts = {"mission": 0, "notification": 0, "context": 0}
        with FIXTURE.open(encoding="utf-8", errors="replace") as fh:
            for record in parsers.iter_records(fh):
                for feed, _event in router.route(record):
                    counts[feed] += 1
        self.assertGreater(counts["mission"], 0)
        self.assertGreater(counts["notification"], 0)
        self.assertGreater(counts["context"], 0)

    def test_noise_lines_do_not_leak_into_emitted_events(self):
        """Verify that trailing noise lines (e.g., [SPAM], [CVARS]) captured
        by the fixture do not corrupt mission/notification/context event text."""
        router = parsers.FeedRouter()
        with FIXTURE.open(encoding="utf-8", errors="replace") as fh:
            for record in parsers.iter_records(fh):
                for feed, event in router.route(record):
                    # Check that event text (if present) does not contain noise markers
                    if "text" in event:
                        self.assertNotIn("SPAM", event["text"],
                            f"SPAM noise leaked into {feed} event text: {event['text'][:100]}")
                        self.assertNotIn("Radiation Heat", event["text"],
                            f"Radiation Heat noise leaked into {feed} event text: {event['text'][:100]}")


# Verbatim from a real Build(12344265) session, 2026-08-13: accepting "A Call to
# Arms". These four records are the whole of what the game logs for a mission on
# this build -- note there is no <CMissionLogEntry::UpdateActiveObjective> among
# them, which is the bug these tests pin.
REAL_UPSERT = (
    "<2026-08-13T02:08:39.857Z> [Notice] <ObjectiveUpserted> Received ObjectiveUpserted "
    "push message for: mission_id b092838d-bee5-4912-9b71-8812dc574628 - objective_id "
    "074bd92d-4f6d-6c1c-b901-3b7496025eb8 - state MISSION_OBJECTIVE_STATE_INPROGRESS - "
    "created 1 - flags=ShowInLog|RespectInheritedVisibility| [Team_GameServices][Missions]"
)
REAL_OBJECTIVE_NOTIFICATION = (
    "<2026-08-13T02:08:39.861Z> [Notice] <SHUDEvent_OnNotification> Added notification "
    '"New Objective: Locate CrimeStat rated criminals and neutralize any encountered. '
    'Criminals part of paid contract work do not qualify.: " [68] to queue. New queue '
    "size: 2, MissionId: [b092838d-bee5-4912-9b71-8812dc574628], ObjectiveId: "
    "[074bd92d-4f6d-6c1c-b901-3b7496025eb8] [Team_CoreGameplayFeatures][Missions][Comms]"
)
REAL_TITLE_NOTIFICATION = (
    "<2026-08-13T02:08:39.438Z> [Notice] <SHUDEvent_OnNotification> Added notification "
    '"Contract Accepted:  A Call to Arms: " [67] to queue. New queue size: 1, MissionId: '
    "[b092838d-bee5-4912-9b71-8812dc574628], ObjectiveId: [] "
    "[Team_CoreGameplayFeatures][Missions][Comms]"
)
REAL_OBJECTIVE_TEXT = (
    "Locate CrimeStat rated criminals and neutralize any encountered. "
    "Criminals part of paid contract work do not qualify.: "
)


class ObjectiveIdFromNotificationTests(unittest.TestCase):
    """Build(12344265): the notification's ObjectiveId is the only text source."""

    def test_extracts_a_populated_objective_id(self):
        event = parsers.parse_notification(REAL_OBJECTIVE_NOTIFICATION)
        self.assertEqual(event["objectiveId"], "074bd92d-4f6d-6c1c-b901-3b7496025eb8")

    def test_an_empty_objective_id_becomes_none(self):
        """'ObjectiveId: []' means not objective-bound. None, not '', so callers
        can test truthiness without special-casing the empty string."""
        event = parsers.parse_notification(REAL_TITLE_NOTIFICATION)
        self.assertIsNone(event["objectiveId"])

    def test_a_notification_without_the_field_still_parses(self):
        record = (
            '<2026-08-08T02:44:59.361Z> [Notice] <SHUDEvent_OnNotification> Added notification '
            '"No objective field here" [1] to queue. New queue size: 1, '
            "MissionId: [11111111-1111-1111-1111-111111111111]"
        )
        event = parsers.parse_notification(record)
        self.assertEqual(event["text"], "No objective field here")
        self.assertIsNone(event["objectiveId"])

    def test_strips_only_the_known_hud_prefix(self):
        self.assertEqual(
            parsers.strip_objective_prefix("New Objective: Kill things: "), "Kill things: "
        )
        self.assertEqual(parsers.strip_objective_prefix("Kill things: "), "Kill things: ")

    def test_keeps_the_trailing_placeholder_colon(self):
        """The ': ' is the game's stripped %ls. Documented as rendering
        literally -- inventing a value it never logged would be worse."""
        self.assertTrue(parsers.strip_objective_prefix("New Objective: X: ").endswith(": "))


class RealBuildMissionFlowTests(unittest.TestCase):
    """End-to-end on the exact records the game wrote, in the order it wrote them."""

    def test_the_real_records_produce_a_visible_objective(self):
        """The headline regression: before this, these two records produced
        nothing at all and the Objectives list was permanently empty."""
        router = parsers.FeedRouter()
        self.assertEqual(router.route(REAL_UPSERT), [])  # text half not here yet
        routed = router.route(REAL_OBJECTIVE_NOTIFICATION)
        feeds = [feed for feed, _ in routed]
        self.assertEqual(feeds, ["notification", "mission"])
        mission = routed[1][1]
        self.assertEqual(mission["missionId"], "b092838d-bee5-4912-9b71-8812dc574628")
        self.assertEqual(mission["objectiveId"], "074bd92d-4f6d-6c1c-b901-3b7496025eb8")
        self.assertEqual(mission["state"], "INPROGRESS")
        self.assertEqual(mission["text"], REAL_OBJECTIVE_TEXT)
        self.assertEqual(mission["textRaw"], REAL_OBJECTIVE_TEXT)
        self.assertIn("ShowInLog", mission["flags"])

    def test_the_notification_keeps_its_own_text_verbatim(self):
        """Only the objective row is de-prefixed; the HUD notification is not."""
        router = parsers.FeedRouter()
        router.route(REAL_UPSERT)
        routed = router.route(REAL_OBJECTIVE_NOTIFICATION)
        notification = routed[0][1]
        self.assertTrue(notification["text"].startswith("New Objective: "))

    def test_the_notification_event_does_not_publish_the_objective_id(self):
        """Smallest payload: objectiveId pairs the halves internally and is not
        part of the notification wire event."""
        router = parsers.FeedRouter()
        notification = router.route(REAL_TITLE_NOTIFICATION)[0][1]
        self.assertEqual(set(notification), {"text", "missionId"})

    def test_a_title_notification_produces_no_mission_event(self):
        """'Contract Accepted: …' has an empty ObjectiveId, so it is a
        notification only -- it must not fabricate an objective."""
        router = parsers.FeedRouter()
        routed = router.route(REAL_TITLE_NOTIFICATION)
        self.assertEqual([feed for feed, _ in routed], ["notification"])

    def test_works_when_the_notification_arrives_before_the_upsert(self):
        """Observed order is upsert-then-notification by 4ms, which is far too
        close to rely on."""
        router = parsers.FeedRouter()
        routed = router.route(REAL_OBJECTIVE_NOTIFICATION)
        self.assertEqual([feed for feed, _ in routed], ["notification"])
        (feed, mission), = router.route(REAL_UPSERT)
        self.assertEqual(feed, "mission")
        self.assertEqual(mission["text"], REAL_OBJECTIVE_TEXT)

    def test_a_later_state_change_reuses_the_remembered_text(self):
        """A bare COMPLETED upsert arrives with no notification beside it.
        Without the text cache it would fail the completeness check and never
        emit -- the objective would appear to vanish on completion."""
        router = parsers.FeedRouter()
        router.route(REAL_UPSERT)
        router.route(REAL_OBJECTIVE_NOTIFICATION)
        completed = REAL_UPSERT.replace(
            "MISSION_OBJECTIVE_STATE_INPROGRESS", "MISSION_OBJECTIVE_STATE_COMPLETED"
        ).replace("created 1", "created 0")
        (feed, mission), = router.route(completed)
        self.assertEqual(feed, "mission")
        self.assertEqual(mission["state"], "COMPLETED")
        self.assertEqual(mission["text"], REAL_OBJECTIVE_TEXT)

    def test_a_hidden_objective_is_still_suppressed_via_the_notification_path(self):
        """§10's HiddenInUI box: the notification contributes no flags, so
        visibility must still be decided by the upsert alone."""
        router = parsers.FeedRouter()
        hidden = REAL_UPSERT.replace("flags=ShowInLog|", "flags=Hidden|")
        router.route(hidden)
        routed = router.route(REAL_OBJECTIVE_NOTIFICATION)
        self.assertEqual([feed for feed, _ in routed], ["notification"])

    def test_a_notification_alone_never_creates_an_objective(self):
        """No upsert means no state and no flags, so nothing may be emitted --
        a notification must not be able to conjure a visible objective."""
        router = parsers.FeedRouter()
        routed = router.route(REAL_OBJECTIVE_NOTIFICATION)
        self.assertEqual([feed for feed, _ in routed], ["notification"])

    def test_the_text_cache_is_bounded(self):
        table = parsers.ObjectiveTable()
        for i in range(parsers._PARTIAL_CAP + 50):
            table.ingest_notification_text(f"objective-{i}", f"text {i}")
        self.assertLessEqual(len(table._texts), parsers._PARTIAL_CAP)


if __name__ == "__main__":
    unittest.main()


# --- SC 5.0 (Build 13468618) records, captured 2026-12-20 from a live session.
# Player handles and GEIDs are replaced with placeholders; the shape is verbatim.
LOCAL_GEID = "200000000001"
OTHER_GEID = "200000000002"

CHARACTER_LOGIN = (
    "<2026-12-20T16:27:15.404Z> [Notice] <AccountLoginCharacterStatus_Character> Character: "
    "createdAt 1797617199336 - updatedAt 1797617199689 - geid " + LOCAL_GEID + " - accountId 1 - "
    "name PilotOne - state STATE_CURRENT [Team_GameServices][Login]"
)
COMMS_ACCEPT = (
    "<2026-12-20T16:39:52.014Z> [Notice] <CommsNotifications> SendCommsNotification "
    "+Missions.Organization.BountyHunterGuild.AgnorKent,Missions.Organization.BountyHunterGuild,"
    "Missions.MissionType.Bounty,Missions.MissionType.Generic,Missions.CommsNotifications.MissionAccept"
    " - [36772b07-2e11-41ba-b40f-02e71ba2b7b2] - Mission: [24793ceb-618e-4fe4-98cc-945511691604],"
    " Player: PilotOne[" + LOCAL_GEID + "] [Team_MissionFeatures][Missions]"
)


def vehicle_destroyed(owner: str, killer: str = "PilotTwo", reason: str = "Collision",
                      before: int = 0, after: int = 2) -> str:
    return (
        "<2026-12-20T16:38:36.370Z> [Notice] <Vehicle Destroyed> Vehicle "
        "'DRAK_Marauder_1008936878908' [1008936878908] class 'DRAK_Marauder' "
        f"(owner player [{owner}], driver [0]) destroyed: reason [{reason}] level [{before}] -> [{after}] "
        f"flags [4066] killer '{killer}' [{owner}] authority [0] [Team_CGP4][Vehicle]"
    )


CLAIM_SENT = (
    "<2026-12-20T16:38:53.159Z> [Notice] <Claim request sent> Sending claim request "
    "[4758b327-eacc-ee07-84ac-5a424c12aea8] to server for entitlement "
    "[urn:sc:platform:entitlement:uuid:f84a64c6-50c1-5fe2-a2ae-556d17ea4be0]. Expedited: 1 "
    "[Team_GameServices][ASOP][Entitlement][Insurance]"
)


class ContractTests(unittest.TestCase):

    def test_reads_type_organization_contact_and_kind(self):
        self.assertEqual(parsers.parse_comms_notification(COMMS_ACCEPT), {
            "missionId": "24793ceb-618e-4fe4-98cc-945511691604",
            "kind": "MissionAccept",
            "types": ["Bounty", "Generic"],
            "organization": "BountyHunterGuild",
            "contact": "AgnorKent",
        })

    def test_never_publishes_the_player(self):
        event = parsers.parse_comms_notification(COMMS_ACCEPT)
        self.assertNotIn("PilotOne", repr(event))
        self.assertNotIn(LOCAL_GEID, repr(event))

    def test_missing_tags_become_empty_not_an_error(self):
        record = COMMS_ACCEPT.replace(
            "+Missions.Organization.BountyHunterGuild.AgnorKent,Missions.Organization.BountyHunterGuild,"
            "Missions.MissionType.Bounty,Missions.MissionType.Generic,", "+"
        )
        event = parsers.parse_comms_notification(record)
        self.assertEqual(event["types"], [])
        self.assertIsNone(event["organization"])
        self.assertIsNone(event["contact"])
        self.assertEqual(event["kind"], "MissionAccept")

    def test_a_line_without_a_mission_is_ignored(self):
        self.assertIsNone(parsers.parse_comms_notification(
            "<2026-12-20T16:39:52.014Z> [Notice] <CommsNotifications> something else entirely"
        ))


class VehicleTests(unittest.TestCase):

    def test_reads_class_reason_and_levels(self):
        event = parsers.parse_vehicle_destroyed(vehicle_destroyed(OTHER_GEID), local_geid=None)
        self.assertEqual(event, {
            "kind": "destroyed",
            "vehicleClass": "DRAK_Marauder",
            "reason": "Collision",
            "levelFrom": 0,
            "levelTo": 2,
            "own": None,
        })

    def test_own_is_true_only_when_the_owner_is_the_local_player(self):
        mine = parsers.parse_vehicle_destroyed(vehicle_destroyed(LOCAL_GEID), local_geid=LOCAL_GEID)
        theirs = parsers.parse_vehicle_destroyed(vehicle_destroyed(OTHER_GEID), local_geid=LOCAL_GEID)
        self.assertTrue(mine["own"])
        self.assertFalse(theirs["own"])

    def test_never_publishes_the_killer_or_any_geid(self):
        event = parsers.parse_vehicle_destroyed(vehicle_destroyed(OTHER_GEID), local_geid=LOCAL_GEID)
        text = repr(event)
        self.assertNotIn("PilotTwo", text)
        self.assertNotIn(OTHER_GEID, text)
        self.assertNotIn(LOCAL_GEID, text)
        self.assertNotIn("1008936878908", text)

    def test_reads_an_insurance_claim(self):
        self.assertEqual(parsers.parse_insurance_claim(CLAIM_SENT),
                         {"kind": "insuranceClaim", "expedited": True})

    def test_reads_the_local_geid_from_the_character_login(self):
        self.assertEqual(parsers.parse_local_geid(CHARACTER_LOGIN), LOCAL_GEID)
        self.assertIsNone(parsers.parse_local_geid(COMMS_ACCEPT))


class Sc5RoutingTests(unittest.TestCase):

    def test_routes_the_new_tags_to_their_feeds(self):
        router = parsers.FeedRouter()
        self.assertEqual(router.route(COMMS_ACCEPT)[0][0], "contract")
        self.assertEqual(router.route(vehicle_destroyed(OTHER_GEID))[0][0], "vehicle")
        self.assertEqual(router.route(CLAIM_SENT)[0][0], "vehicle")

    def test_the_login_record_is_learned_not_published(self):
        router = parsers.FeedRouter()
        self.assertEqual(router.route(CHARACTER_LOGIN), [])
        [(feed, event)] = router.route(vehicle_destroyed(LOCAL_GEID))
        self.assertTrue(event["own"])

    def test_a_seeded_geid_marks_own_vehicles(self):
        router = parsers.FeedRouter(local_geid=LOCAL_GEID)
        [(_, mine)] = router.route(vehicle_destroyed(LOCAL_GEID))
        [(_, theirs)] = router.route(vehicle_destroyed(OTHER_GEID))
        self.assertTrue(mine["own"])
        self.assertFalse(theirs["own"])
