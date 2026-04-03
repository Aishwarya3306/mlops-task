"""
MLOps-style batch job: Rolling Mean Signal Generator
Reproducible | Observable | Deployment-ready
"""

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml


def parse_args():
    parser = argparse.ArgumentParser(description="Rolling Mean Signal Generator")
    parser.add_argument("--input",    required=True, help="Path to input CSV (OHLCV data)")
    parser.add_argument("--config",   required=True, help="Path to config YAML")
    parser.add_argument("--output",   required=True, help="Path for output metrics JSON")
    parser.add_argument("--log-file", required=True, dest="log_file", help="Path for log file")
    return parser.parse_args()


def setup_logging(log_file: str) -> logging.Logger:
    logger = logging.getLogger("mlops_job")
    logger.setLevel(logging.DEBUG)
    fmt = logging.Formatter("%(asctime)s | %(levelname)-8s | %(message)s", datefmt="%Y-%m-%dT%H:%M:%S")
    fh = logging.FileHandler(log_file, mode="w")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(ch)
    return logger


def write_metrics(output_path: str, payload: dict):
    with open(output_path, "w") as f:
        json.dump(payload, f, indent=2)
    print(json.dumps(payload, indent=2))


def load_config(config_path: str, logger: logging.Logger) -> dict:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    with open(path, "r") as f:
        cfg = yaml.safe_load(f)
    if not isinstance(cfg, dict):
        raise ValueError("Config file is not a valid YAML mapping.")
    required_keys = {"seed", "window", "version"}
    missing = required_keys - cfg.keys()
    if missing:
        raise ValueError(f"Config missing required fields: {missing}")
    if not isinstance(cfg["seed"], int):
        raise ValueError(f"'seed' must be an integer, got: {type(cfg['seed'])}")
    if not isinstance(cfg["window"], int) or cfg["window"] < 1:
        raise ValueError(f"'window' must be a positive integer, got: {cfg['window']}")
    if not isinstance(cfg["version"], str):
        raise ValueError(f"'version' must be a string, got: {type(cfg['version'])}")
    logger.info(f"Config loaded — seed={cfg['seed']}, window={cfg['window']}, version={cfg['version']}")
    return cfg


def load_dataset(input_path: str, logger: logging.Logger) -> pd.DataFrame:
    path = Path(input_path)
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    if path.stat().st_size == 0:
        raise ValueError(f"Input file is empty: {input_path}")
    try:
        df = pd.read_csv(path)
    except Exception as e:
        raise ValueError(f"Invalid CSV format: {e}")
    if df.empty:
        raise ValueError("CSV loaded but contains no rows.")
    if "close" not in df.columns:
        raise ValueError(f"Required column 'close' missing. Found columns: {list(df.columns)}")
    if df["close"].isnull().all():
        raise ValueError("Column 'close' exists but contains only null values.")
    logger.info(f"Dataset loaded — rows={len(df)}, columns={list(df.columns)}")
    return df


def process(df: pd.DataFrame, cfg: dict, logger: logging.Logger) -> dict:
    seed   = cfg["seed"]
    window = cfg["window"]
    np.random.seed(seed)
    logger.info(f"Random seed set: {seed}")
    logger.info(f"Computing rolling mean with window={window} ...")
    df["rolling_mean"] = df["close"].rolling(window=window, min_periods=window).mean()
    nan_rows = df["rolling_mean"].isnull().sum()
    logger.info(f"Rolling mean computed — {nan_rows} NaN rows (first {window-1} rows excluded from signal)")
    logger.info("Generating binary signal (1 if close > rolling_mean, else 0) ...")
    valid_mask = df["rolling_mean"].notna()
    df["signal"] = np.where(valid_mask & (df["close"] > df["rolling_mean"]), 1, 0)
    rows_with_signal = valid_mask.sum()
    signal_rate = df.loc[valid_mask, "signal"].mean()
    logger.info(f"Signal generated — rows_with_valid_signal={rows_with_signal}, signal_rate={signal_rate:.4f}")
    return {"rows_processed": len(df), "signal_rate": round(float(signal_rate), 4)}


def main():
    args   = parse_args()
    logger = setup_logging(args.log_file)
    logger.info("=" * 60)
    logger.info("JOB START — Rolling Mean Signal Generator")
    logger.info("=" * 60)
    start_time = time.time()
    cfg = None

    try:
        cfg     = load_config(args.config, logger)
        df      = load_dataset(args.input, logger)
        results = process(df, cfg, logger)
        latency_ms = int((time.time() - start_time) * 1000)
        metrics = {
            "version":        cfg["version"],
            "rows_processed": results["rows_processed"],
            "metric":         "signal_rate",
            "value":          results["signal_rate"],
            "latency_ms":     latency_ms,
            "seed":           cfg["seed"],
            "status":         "success",
        }
        logger.info(f"Metrics summary: {json.dumps(metrics)}")
        write_metrics(args.output, metrics)
        logger.info("=" * 60)
        logger.info(f"JOB END — status=success | latency={latency_ms}ms")
        logger.info("=" * 60)
        sys.exit(0)

    except Exception as exc:
        latency_ms = int((time.time() - start_time) * 1000)
        logger.exception(f"Job failed with error: {exc}")
        error_metrics = {
            "version":       cfg["version"] if cfg else "unknown",
            "status":        "error",
            "error_message": str(exc),
            "latency_ms":    latency_ms,
        }
        write_metrics(args.output, error_metrics)
        logger.info("=" * 60)
        logger.info("JOB END — status=error")
        logger.info("=" * 60)
        sys.exit(1)


if __name__ == "__main__":
    main()
