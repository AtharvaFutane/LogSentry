from datetime import date
from logsentry.reports.charts import render_severity_chart
import os

class ReportGenerator:
    def __init__(self, repository):
        self.repository = repository
        # Ensure reports directory exists
        os.makedirs("reports", exist_ok=True)

    def generate_daily_report(self, report_date: date) -> dict:
        total, breakdown, top_errors = self.repository.get_daily_stats(report_date)
        chart_path = render_severity_chart(report_date, breakdown)
        self.repository.save_daily_report(report_date, total, breakdown, top_errors, chart_path)
        return {
            "total": total, 
            "breakdown": breakdown, 
            "top_errors": top_errors, 
            "chart_path": chart_path
        }
