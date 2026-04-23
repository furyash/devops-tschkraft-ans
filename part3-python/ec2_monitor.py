#!/usr/bin/env python3
"""
EC2 CPU Monitor

Fetches running EC2 instances and queries CloudWatch for CPU utilization.
Generates a JSON report flagging instances above a configured threshold.
"""

import argparse
import json
import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import fmean
from typing import Any

# Default settings (can be overridden by config.json or CLI)
DEFAULT_THRESHOLD = 80.0
DEFAULT_TAG_KEYS = ["Name", "Environment", "Project"]
LOGGER = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Monitor EC2 CPU utilization and generate a JSON report."
    )
    parser.add_argument(
        "--region",
        type=str,
        help="AWS region to scan. Use 'all' to scan all available regions.",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        help="CPU utilization alert threshold (e.g., 80.0). Overrides config.json.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="ec2_report.json",
        help="Path for the output JSON report (default: ec2_report.json)",
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config.json",
        help="Path to the JSON configuration file (default: config.json)",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Set the logging level.",
    )
    return parser.parse_args()


def configure_logging(level_name: str) -> None:
    """Configure standard logging."""
    level = getattr(logging, level_name.upper())
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def create_aws_session() -> Any:
    """Create and return a boto3 session, handling import errors gracefully."""
    try:
        import boto3
        return boto3.Session()
    except ImportError as exc:
        raise RuntimeError("boto3 is not installed. Please install it with 'pip install boto3'") from exc


def load_config(path: Path) -> dict[str, Any]:
    """Load the JSON configuration file. Returns empty dict if not found."""
    if not path.exists():
        LOGGER.warning("Config file '%s' not found. Using defaults/CLI.", path)
        return {}

    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Failed to parse {path}: invalid JSON.") from exc


def normalize_tags(tags_list: list[dict[str, str]] | None) -> dict[str, str]:
    """Convert AWS tag list format into a standard dictionary."""
    if not tags_list:
        return {}
    return {tag.get("Key", ""): tag.get("Value", "") for tag in tags_list}


def resolve_regions(session: Any, cli_region: str | None, config: dict[str, Any]) -> list[str]:
    """Determine which AWS regions to scan."""
    if cli_region:
        if cli_region.lower() == "all":
            ec2 = session.client("ec2", region_name="us-east-1")
            return [region["RegionName"] for region in ec2.describe_regions()["Regions"]]
        return [cli_region]

    regions = config.get("regions", [])
    if not regions:
        LOGGER.warning("No regions specified. Defaulting to us-east-1.")
        return ["us-east-1"]

    return [str(r) for r in regions]


def resolve_threshold(args: argparse.Namespace, config: dict[str, Any]) -> float:
    """Resolve CPU threshold: CLI overrides config."""
    if args.threshold is not None:
        return args.threshold

    value = config.get("alert_threshold", DEFAULT_THRESHOLD)
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("alert_threshold in config.json must be numeric.") from exc


def resolve_tag_keys(config: dict[str, Any]) -> list[str]:
    """Get which instance tag keys to include in the report."""
    value = config.get("instance_tag_keys", DEFAULT_TAG_KEYS)
    if not isinstance(value, list) or not value:
        return DEFAULT_TAG_KEYS
    return [str(item) for item in value]


def list_running_instances(
    session: Any,
    region: str,
) -> list[dict[str, Any]]:
    """List all running EC2 instances in a region using pagination."""
    ec2 = session.client("ec2", region_name=region)
    paginator = ec2.get_paginator("describe_instances")
    instances: list[dict[str, Any]] = []

    for page in paginator.paginate(
        Filters=[{"Name": "instance-state-name", "Values": ["running"]}]
    ):
        for reservation in page.get("Reservations", []):
            instances.extend(reservation.get("Instances", []))

    return instances


def get_cpu_statistics(
    session: Any,
    region: str,
    instance_id: str,
) -> dict[str, Any]:
    """Query CloudWatch for CPU utilization (last 1 hour, 5-min intervals)."""
    cloudwatch = session.client("cloudwatch", region_name=region)
    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(hours=1)

    response = cloudwatch.get_metric_statistics(
        Namespace="AWS/EC2",
        MetricName="CPUUtilization",
        Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
        StartTime=start_time,
        EndTime=end_time,
        Period=300,  # 5-minute intervals
        Statistics=["Average", "Minimum", "Maximum"],
        Unit="Percent",
    )

    datapoints = response.get("Datapoints", [])
    if not datapoints:
        return {
            "average": 0.0,
            "minimum": 0.0,
            "maximum": 0.0,
            "datapoints": 0,
            "window_start_utc": start_time.isoformat(),
            "window_end_utc": end_time.isoformat(),
        }

    averages = [float(point.get("Average", 0.0)) for point in datapoints]
    minimums = [float(point.get("Minimum", 0.0)) for point in datapoints]
    maximums = [float(point.get("Maximum", 0.0)) for point in datapoints]

    return {
        "average": round(fmean(averages), 2),
        "minimum": round(min(minimums), 2),
        "maximum": round(max(maximums), 2),
        "datapoints": len(datapoints),
        "window_start_utc": start_time.isoformat(),
        "window_end_utc": end_time.isoformat(),
    }


def build_instance_record(
    region: str,
    instance: dict[str, Any],
    cpu_stats: dict[str, Any],
    threshold: float,
    tag_keys: list[str],
) -> dict[str, Any]:
    """Build a single instance report record with CPU data and alert flag."""
    tags = normalize_tags(instance.get("Tags"))
    selected_tags = {key: tags[key] for key in tag_keys if key in tags}
    name = tags.get("Name", "")

    return {
        "region": region,
        "instance_id": instance.get("InstanceId", ""),
        "name": name,
        "instance_type": instance.get("InstanceType", ""),
        "private_ip": instance.get("PrivateIpAddress", ""),
        "public_ip": instance.get("PublicIpAddress", ""),
        "availability_zone": instance.get("Placement", {}).get("AvailabilityZone", ""),
        "state": instance.get("State", {}).get("Name", ""),
        "tags": selected_tags,
        "cpu_utilization": cpu_stats,
        "alert": cpu_stats["average"] > threshold,
    }


def write_report(path: Path, report: dict[str, Any]) -> None:
    """Write the final JSON report to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")


def main() -> int:
    """Main execution entry point. Returns exit code."""
    args = parse_args()
    configure_logging(args.log_level)

    try:
        session = create_aws_session()
        from botocore.exceptions import BotoCoreError, ClientError
    except RuntimeError as exc:
        LOGGER.error("%s", exc)
        return 1
    except ModuleNotFoundError:
        LOGGER.error("botocore is required. Install it with: pip install boto3")
        return 1

    aws_error_types = (BotoCoreError, ClientError)

    try:
        config = load_config(Path(args.config))
        regions = resolve_regions(session, args.region, config)
        threshold = resolve_threshold(args, config)
        tag_keys = resolve_tag_keys(config)
    except ValueError as exc:
        LOGGER.error("%s", exc)
        return 1

    report: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "notification_email": config.get("notification_email", ""),
        "threshold": threshold,
        "regions": regions,
        "instances": [],
        "errors": [],
        "summary": {},
    }

    instances_scanned = 0
    alerts_found = 0

    for region in regions:
        LOGGER.info("Scanning region %s", region)

        try:
            instances = list_running_instances(session, region)
        except aws_error_types as exc:
            message = f"Failed to list instances in {region}: {exc}"
            LOGGER.error("%s", message)
            report["errors"].append(message)
            continue

        LOGGER.info("Found %d running instance(s) in %s", len(instances), region)

        for instance in instances:
            instance_id = instance.get("InstanceId", "unknown")

            try:
                cpu_stats = get_cpu_statistics(session, region, instance_id)
            except aws_error_types as exc:
                message = f"Failed to query CloudWatch for {instance_id} in {region}: {exc}"
                LOGGER.warning("%s", message)
                report["errors"].append(message)
                continue

            record = build_instance_record(region, instance, cpu_stats, threshold, tag_keys)
            report["instances"].append(record)
            instances_scanned += 1

            if record["alert"]:
                alerts_found += 1
                LOGGER.warning(
                    "High CPU detected for %s (%s) in %s: avg=%s%%",
                    instance_id,
                    record["name"],
                    region,
                    record["cpu_utilization"]["average"],
                )

    report["instances"].sort(key=lambda item: (item["region"], item["name"], item["instance_id"]))
    report["summary"] = {
        "regions_scanned": len(regions),
        "instances_scanned": instances_scanned,
        "alerts_found": alerts_found,
        "errors_found": len(report["errors"]),
    }

    output_path = Path(args.output)

    try:
        write_report(output_path, report)
    except OSError as exc:
        LOGGER.error("Failed to write report to %s: %s", output_path, exc)
        return 1

    LOGGER.info("Report written to %s", output_path)

    print(f"\nReport saved to: {output_path}")
    print(f"   Regions scanned:  {len(regions)}")
    print(f"   Instances found:  {instances_scanned}")
    print(f"   Alerts (>{threshold}%): {alerts_found}")

    if alerts_found > 0:
        print("\nFlagged instances:")
        for inst in report["instances"]:
            if inst["alert"]:
                print(f"   - {inst['instance_id']} ({inst['name']}) "
                      f"avg={inst['cpu_utilization']['average']}%")

    return 0


if __name__ == "__main__":
    sys.exit(main())
