import pytest

from app.ingestion import TeamsVttParseError, parse_teams_vtt

TEAMS_VTT = """WEBVTT

00:00:01.200 --> 00:00:04.500
<v Anna>I'll finish the authentication API by Friday.</v>

00:00:05.000 --> 00:00:07.000
<v Marc>Great, please link the test evidence.</v>
"""


def test_teams_vtt_normalizes_speakers_timestamps_and_source() -> None:
    transcript = parse_teams_vtt(TEAMS_VTT, "teams-m1")

    assert transcript.platform == "microsoft_teams"
    assert transcript.source_format == "webvtt"
    assert transcript.source_text == TEAMS_VTT
    assert transcript.segments[0].speaker_name == "Anna"
    assert transcript.segments[0].start_ms == 1200
    assert transcript.segments[0].end_ms == 4500
    assert transcript.segments[0].source_reference == "vtt-cue-1"
    assert transcript.segments[1].text == "Great, please link the test evidence."


def test_teams_vtt_rejects_empty_or_untimed_content() -> None:
    with pytest.raises(TeamsVttParseError):
        parse_teams_vtt("WEBVTT\n\nNo cues", "teams-m1")
