import logging
from typing import List
from logsentry.models import AlertRule

class AlertManager:
    def __init__(self, rules: List[AlertRule], repository, notifier):
        self.rules = rules
        self.repository = repository
        self.notifier = notifier

    def evaluate_all(self):
        """Call this periodically."""
        for rule in self.rules:
            if not rule.enabled:
                continue
                
            count, samples = self.repository.count_recent(
                severity=rule.severity, window_minutes=rule.window_minutes
            )
            
            if count >= rule.threshold_count:
                self._trigger(rule, count, samples)

    def _trigger(self, rule: AlertRule, count: int, samples: List[str]):
        subject = f"[LogSentry Alert] {rule.name}: {count} {rule.severity} events"
        body = self._format_body(rule, count, samples)
        
        logging.info(f"Triggering alert {rule.name}: {count} events matched.")
        sent = self.notifier.send(subject, body)
        
        self.repository.record_alert(rule.id, count, samples, sent)
        
    def _format_body(self, rule: AlertRule, count: int, samples: List[str]) -> str:
        body = f"Alert Rule '{rule.name}' triggered.\n"
        body += f"Threshold: {rule.threshold_count} events in {rule.window_minutes} minutes.\n"
        body += f"Actual: {count} {rule.severity} events recorded.\n\n"
        body += "Recent sample messages:\n"
        for i, sample in enumerate(samples, 1):
            body += f"{i}. {sample}\n"
        return body
