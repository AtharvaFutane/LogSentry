import pytest
from unittest.mock import MagicMock
from logsentry.models import AlertRule
from logsentry.alerts.manager import AlertManager

def test_alert_manager_trigger(mocker):
    # Mock dependencies
    repo = MagicMock()
    repo.count_recent.return_value = (15, ["error 1", "error 2"])
    
    notifier = MagicMock()
    notifier.send.return_value = True
    
    rule = AlertRule(id=1, name="test_rule", severity="ERROR", threshold_count=10, window_minutes=5)
    
    manager = AlertManager([rule], repo, notifier)
    manager.evaluate_all()
    
    # Assert count_recent was called with rule parameters
    repo.count_recent.assert_called_once_with(severity="ERROR", window_minutes=5)
    
    # Assert email was sent
    notifier.send.assert_called_once()
    subject = notifier.send.call_args[0][0]
    assert "[LogSentry Alert]" in subject
    assert "15 ERROR events" in subject
    
    # Assert alert was recorded
    repo.record_alert.assert_called_once_with(1, 15, ["error 1", "error 2"], True)

def test_alert_manager_no_trigger():
    # Mock dependencies
    repo = MagicMock()
    repo.count_recent.return_value = (5, ["error 1"]) # Below threshold
    
    notifier = MagicMock()
    
    rule = AlertRule(id=1, name="test_rule", severity="ERROR", threshold_count=10, window_minutes=5)
    
    manager = AlertManager([rule], repo, notifier)
    manager.evaluate_all()
    
    repo.count_recent.assert_called_once()
    notifier.send.assert_not_called()
    repo.record_alert.assert_not_called()

def test_alert_manager_email_failure():
    repo = MagicMock()
    repo.count_recent.return_value = (15, ["error 1"])
    
    notifier = MagicMock()
    notifier.send.return_value = False # Simulates failure
    
    rule = AlertRule(id=1, name="test_rule", severity="ERROR", threshold_count=10, window_minutes=5)
    manager = AlertManager([rule], repo, notifier)
    manager.evaluate_all()
    
    repo.record_alert.assert_called_once_with(1, 15, ["error 1"], False)
