# MLOps Batch Job — Rolling Mean Signal Generator

A minimal MLOps-style batch job that computes a rolling mean on OHLCV price data and generates a binary trading signal. Built for **reproducibility**, **observability**, and **deployment readiness**.

---

## Project Structure

```
mlops-task/
├── run.py             # Main batch job
├── config.yaml        # Job configuration
├── data.csv           # Input OHLCV dataset (10,000 rows)
├── requirements.txt   # Python dependencies
├── Dockerfile         # Docker build spec
├── metrics.json       # Sample output from successful run
├── run.log            # Sample log from successful run
└── README.md          # This file
```

---

## Local Run Instructions

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the job

```bash
python run.py --input data.csv --config config.yaml --output metrics.json --log-file run.log
```

### 3. Check outputs

```bash
cat metrics.json   # structured metrics
cat run.log        # detailed execution log
```

---

## Docker Build & Run

### Build the image

```bash
docker build -t mlops-task .
```

### Run the container

```bash
docker run --rm mlops-task
```

The container will:
- Run the full job internally using bundled `data.csv` and `config.yaml`
- Print the final `metrics.json` to stdout
- Exit with code `0` on success, non-zero on failure

---

## Configuration (`config.yaml`)

| Field     | Type   | Description                        |
|-----------|--------|------------------------------------|
| `seed`    | int    | Random seed for reproducibility    |
| `window`  | int    | Rolling mean window size           |
| `version` | string | Pipeline version tag               |

Example:
```yaml
seed: 42
window: 5
version: "v1"
```

---

## Example `metrics.json` Output

**Success:**
```json
{
  "version": "v1",
  "rows_processed": 10000,
  "metric": "signal_rate",
  "value": 0.4991,
  "latency_ms": 28,
  "seed": 42,
  "status": "success"
}
```

**Error:**
```json
{
  "version": "v1",
  "status": "error",
  "error_message": "Required column 'close' missing.",
  "latency_ms": 5
}
```

---

## Signal Logic

- Computes rolling mean on `close` column using configured `window`
- First `window - 1` rows have no rolling mean (NaN) → signal defaults to `0`
- `signal = 1` if `close > rolling_mean`, else `signal = 0`
- `signal_rate` = mean of signal over rows with valid rolling mean

---

## Error Handling

The job handles these gracefully (writes error JSON + exits non-zero):
- Missing input file
- Empty file
- Invalid CSV format
- Missing `close` column
- Invalid/missing config fields
