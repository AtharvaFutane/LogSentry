import os
import matplotlib
matplotlib.use("Agg")  # headless — no display server
import matplotlib.pyplot as plt
from datetime import date

def render_severity_chart(report_date: date, breakdown: dict) -> str:
    fig, ax = plt.subplots(figsize=(6, 4))
    
    # Sort severities in a logical order
    order = ["CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"]
    severities = []
    counts = []
    for sev in order:
        if sev in breakdown:
            severities.append(sev)
            counts.append(breakdown[sev])
    
    # Add any remaining severities
    for sev, count in breakdown.items():
        if sev not in order:
            severities.append(sev)
            counts.append(count)
            
    # Color mapping
    color_map = {
        "CRITICAL": "#8b0000",
        "ERROR": "#ff4500",
        "WARNING": "#ffa500",
        "INFO": "#1e90ff",
        "DEBUG": "#808080"
    }
    colors = [color_map.get(s, "#000000") for s in severities]

    ax.bar(severities, counts, color=colors)
    ax.set_title(f"Log Severity Breakdown — {report_date}")
    ax.set_ylabel("Count")
    
    path = os.path.join("reports", f"{report_date}_severity.png")
    fig.savefig(path, dpi=100, bbox_inches="tight")
    plt.close(fig)
    return path
