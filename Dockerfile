# Zero-dependency image: the offline harness needs only the stdlib.
FROM python:3.11-slim

WORKDIR /app
COPY eval_harness/ ./eval_harness/
COPY data/ ./data/

# Default: score the fixed pipeline and gate at 90% row-correct.
ENTRYPOINT ["python", "-m", "eval_harness.run"]
CMD ["--threshold", "0.90"]
