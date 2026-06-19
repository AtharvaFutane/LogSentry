# LogSentry Benchmarks

This document records the measured performance characteristics of LogSentry.

## Methodology

*Test Environment*: [To be filled in by the user, e.g., WSL2 Ubuntu 22.04 on Intel Core i7, 16GB RAM]
*Database*: [To be filled in, e.g., PostgreSQL 14 running via Docker Desktop]
*Log Generator*: A simple python script writing random nginx-format logs to a test file at varying rates.

## Metrics

### Ingestion Throughput

- **Max Sustained Ingestion Rate**: [TODO: Measure and insert e.g., 5,000 lines/sec]
- **Batch Size Used**: 100

### End-to-End Latency

Time from line written to disk to available in `log_entries` table.

- **p50 Latency**: [TODO: Measure]
- **p99 Latency**: [TODO: Measure]

### Alerting Latency

Time from threshold-breaking log line written to disk to SMTP send command initiated.

- **Detection Latency**: [TODO: Measure]
