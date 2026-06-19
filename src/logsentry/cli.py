import argparse
import sys
from datetime import datetime
from logsentry.models import SearchFilters
from logsentry.db.repository import LogRepository
from logsentry.reports.generator import ReportGenerator
from logsentry.config_loader import load_config
from logsentry.db.connection import close_connection_pool

def parse_args():
    parser = argparse.ArgumentParser(description="LogSentry CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    # Search command
    search_parser = subparsers.add_parser("search", help="Search log entries")
    search_parser.add_argument("--source", help="Filter by log source name")
    search_parser.add_argument("--severity", help="Filter by severity (INFO, ERROR, etc.)")
    search_parser.add_argument("--since", help="Filter by start time (YYYY-MM-DD HH:MM)")
    search_parser.add_argument("--until", help="Filter by end time (YYYY-MM-DD HH:MM)")
    search_parser.add_argument("--keyword", help="Full text search on message")
    search_parser.add_argument("--limit", type=int, default=100, help="Max results to return")
    
    # Tail command
    tail_parser = subparsers.add_parser("tail", help="Tail recent log entries")
    tail_parser.add_argument("--source", required=True, help="Filter by log source name")
    tail_parser.add_argument("--limit", type=int, default=50, help="Max results to return")
    
    # Report command
    report_parser = subparsers.add_parser("report", help="Generate daily report")
    report_parser.add_argument("--date", required=True, help="Report date (YYYY-MM-DD)")
    
    return parser.parse_args()

def handle_search(args, repo):
    start_time = datetime.strptime(args.since, "%Y-%m-%d %H:%M") if args.since else None
    end_time = datetime.strptime(args.until, "%Y-%m-%d %H:%M") if args.until else None
    
    filters = SearchFilters(
        source_name=args.source,
        severity=args.severity,
        start_time=start_time,
        end_time=end_time,
        keyword=args.keyword,
        limit=args.limit
    )
    
    results = repo.search(filters)
    if not results:
        print("No results found.")
        return
        
    print(f"{'TIMESTAMP':<25} | {'SEVERITY':<8} | {'SOURCE':<15} | {'MESSAGE'}")
    print("-" * 80)
    for entry in reversed(results): # print oldest first from the recent batch
        ts = entry.timestamp.strftime("%Y-%m-%d %H:%M:%S")
        print(f"{ts:<25} | {entry.severity:<8} | {entry.source_name:<15} | {entry.message}")

def handle_tail(args, repo):
    filters = SearchFilters(source_name=args.source, limit=args.limit)
    results = repo.search(filters)
    
    if not results:
        print("No results found.")
        return
        
    for entry in reversed(results):
        ts = entry.timestamp.strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{ts}] {entry.severity}: {entry.message}")

def handle_report(args, repo):
    report_date = datetime.strptime(args.date, "%Y-%m-%d").date()
    generator = ReportGenerator(repo)
    result = generator.generate_daily_report(report_date)
    
    print(f"Daily Report for {report_date}")
    print("=" * 40)
    print(f"Total Entries: {result['total']}")
    print("\nSeverity Breakdown:")
    for sev, count in result['breakdown'].items():
        print(f"  {sev}: {count}")
        
    print("\nTop Errors:")
    for error in result['top_errors']:
        print(f"  {error['count']}x: {error['message']}")
        
    print(f"\nChart saved to: {result['chart_path']}")

def main():
    args = parse_args()
    
    # Load config to initialize DB pool
    load_config()
    repo = LogRepository()
    
    try:
        if args.command == "search":
            handle_search(args, repo)
        elif args.command == "tail":
            handle_tail(args, repo)
        elif args.command == "report":
            handle_report(args, repo)
    finally:
        close_connection_pool()

if __name__ == "__main__":
    main()
