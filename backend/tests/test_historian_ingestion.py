
import pandas as pd
import pytest

from app.services.historian.historian_loader import HistorianLoader


class FakeLoader:
    """Return a prepared DataFrame without reading or uploading a file."""

    dataframe = None

    @classmethod
    def read(cls, contents):
        return cls.dataframe.copy()


@pytest.fixture
def fake_loader(monkeypatch):
    monkeypatch.setitem(
        HistorianLoader.SUPPORTED_FORMATS,
        ".csv",
        FakeLoader,
    )
    monkeypatch.setitem(
        HistorianLoader.SUPPORTED_FORMATS,
        ".xlsx",
        FakeLoader,
    )
    return FakeLoader


def test_standard_eight_column_dataset(fake_loader):
    fake_loader.dataframe = pd.DataFrame({
        "Timestamp": ["2026-07-29 10:00:00"],
        "Station": ["Machakos"],
        "VoltageLevel": ["132kV"],
        "Feeder": ["Feeder 1"],
        "Device": ["Circuit Breaker"],
        "Alarm": ["Breaker Open"],
        "Severity": ["Major"],
        "EventState": ["Open"],
    })

    result = HistorianLoader.load(
        "sample.csv",
        b"test data",
    )

    assert len(result) == 1
    assert result.iloc[0]["Station"] == "Machakos"
    assert result.iloc[0]["Alarm"] == "Breaker Open"


def test_kplc_two_column_soe(fake_loader):
    fake_loader.dataframe = pd.DataFrame({
        "Time": ["2026-07-29 10:00:00"],
        "text": ["MKS  132KV  Feeder 1  Circuit Breaker  Operated"],
    })

    result = HistorianLoader.load(
        "soe.csv",
        b"test data",
    )

    assert len(result) == 1
    assert result.iloc[0]["Station"] == "MKS"
    assert result.iloc[0]["VoltageLevel"] == "132 kV"
    assert result.iloc[0]["Feeder"] == "Feeder 1"
    assert result.iloc[0]["EventState"] == "Operated"
    assert result.iloc[0]["ParseStatus"] == "Parsed"


def test_kplc_soe_with_extra_metadata_columns(fake_loader):
    fake_loader.dataframe = pd.DataFrame({
        "Time": ["2026-07-29 10:00:00"],
        "text": ["MKS  132KV  Feeder 1  Circuit Breaker  Closed"],
        "Operator": ["Control Room"],
        "Sequence": [101],
    })

    result = HistorianLoader.load(
        "soe_with_metadata.xlsx",
        b"test data",
    )

    assert len(result) == 1
    assert result.iloc[0]["Station"] == "MKS"
    assert result.iloc[0]["EventState"] == "Closed"
    assert result.iloc[0]["ParseStatus"] == "Parsed"


def test_unparseable_soe_text_is_retained(fake_loader):
    fake_loader.dataframe = pd.DataFrame({
        "Time": ["2026-07-29 10:00:00"],
        "text": ["Unrecognized event format"],
    })

    result = HistorianLoader.load(
        "soe.csv",
        b"test data",
    )

    assert len(result) == 1
    assert result.iloc[0]["ParseStatus"] == "Unparsed"
    assert result.iloc[0]["RawText"] == "Unrecognized event format"


def test_invalid_soe_timestamp_is_rejected(fake_loader):
    fake_loader.dataframe = pd.DataFrame({
        "Time": ["not-a-valid-timestamp"],
        "text": ["MKS  132KV  Feeder 1  Circuit Breaker  Operated"],
    })

    with pytest.raises(ValueError, match="invalid timestamps"):
        HistorianLoader.load(
            "soe.csv",
            b"test data",
        )


def test_unsupported_file_extension_is_rejected():
    with pytest.raises(ValueError, match="Unsupported file format"):
        HistorianLoader.load(
            "alarms.pdf",
            b"test data",
        )
