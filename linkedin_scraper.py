#!/usr/bin/env python3
"""
LinkedIn Profile Scraper using Bright Data Web Scraper API.

Reads a CSV of LinkedIn profile URLs, scrapes profile data via Bright Data,
and outputs profile pictures and work experience bios.
"""

import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

import requests

# Bright Data API configuration
BRIGHTDATA_API_BASE = "https://api.brightdata.com"
LINKEDIN_PROFILES_DATASET_ID = "gd_l1viktl72bvl7bjuj0"

TRIGGER_URL = f"{BRIGHTDATA_API_BASE}/datasets/v3/trigger"
PROGRESS_URL = f"{BRIGHTDATA_API_BASE}/datasets/v3/progress"
SNAPSHOT_URL = f"{BRIGHTDATA_API_BASE}/datasets/v3/snapshot"


def get_api_token():
    """Get Bright Data API token from environment variable."""
    token = os.environ.get("BRIGHTDATA_API_TOKEN")
    if not token:
        print(
            "Error: BRIGHTDATA_API_TOKEN environment variable is not set.\n"
            "Get your API token from https://brightdata.com/cp/setting/users\n"
            "Then set it: export BRIGHTDATA_API_TOKEN='your_token_here'",
            file=sys.stderr,
        )
        sys.exit(1)
    return token


def read_linkedin_urls(csv_path):
    """
    Read LinkedIn URLs from a CSV file.

    Supports CSVs with:
    - A column named 'url', 'linkedin_url', 'linkedin', or 'profile_url'
    - A single-column CSV with no header (all values are URLs)
    """
    urls = []
    path = Path(csv_path)

    if not path.exists():
        print(f"Error: CSV file not found: {csv_path}", file=sys.stderr)
        sys.exit(1)

    with open(path, "r", encoding="utf-8-sig") as f:
        # Peek at the first line to determine format
        sample = f.read(4096)
        f.seek(0)

        sniffer = csv.Sniffer()
        try:
            has_header = sniffer.has_header(sample)
        except csv.Error:
            has_header = False

        reader = csv.reader(f)

        if has_header:
            headers = next(reader)
            headers_lower = [h.strip().lower() for h in headers]

            # Find the URL column
            url_col = None
            for candidate in ["url", "linkedin_url", "linkedin", "profile_url", "link"]:
                if candidate in headers_lower:
                    url_col = headers_lower.index(candidate)
                    break

            if url_col is None:
                # Try to find a column containing linkedin URLs
                for row in reader:
                    for i, val in enumerate(row):
                        if "linkedin.com/in/" in val:
                            url_col = i
                            urls.append(val.strip())
                            break
                    if url_col is not None:
                        break

                if url_col is None:
                    print(
                        "Error: Could not find a LinkedIn URL column in the CSV.\n"
                        "Expected a column named: url, linkedin_url, linkedin, profile_url, or link",
                        file=sys.stderr,
                    )
                    sys.exit(1)

            for row in reader:
                if url_col < len(row) and row[url_col].strip():
                    urls.append(row[url_col].strip())
        else:
            for row in reader:
                for val in row:
                    val = val.strip()
                    if "linkedin.com" in val:
                        urls.append(val)

    if not urls:
        print("Error: No LinkedIn URLs found in the CSV file.", file=sys.stderr)
        sys.exit(1)

    return urls


def trigger_scrape(urls, api_token):
    """Trigger an async scrape job via Bright Data."""
    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json",
    }
    params = {
        "dataset_id": LINKEDIN_PROFILES_DATASET_ID,
        "format": "json",
    }
    payload = [{"url": url} for url in urls]

    print(f"Triggering scrape for {len(urls)} LinkedIn profile(s)...")

    resp = requests.post(TRIGGER_URL, headers=headers, params=params, json=payload)

    if resp.status_code != 200:
        print(f"Error triggering scrape: {resp.status_code} - {resp.text}", file=sys.stderr)
        sys.exit(1)

    data = resp.json()
    snapshot_id = data.get("snapshot_id")

    if not snapshot_id:
        print(f"Error: No snapshot_id returned. Response: {data}", file=sys.stderr)
        sys.exit(1)

    print(f"Scrape triggered. Snapshot ID: {snapshot_id}")
    return snapshot_id


def wait_for_results(snapshot_id, api_token, poll_interval=10, max_wait=600):
    """Poll the progress endpoint until the snapshot is ready."""
    headers = {"Authorization": f"Bearer {api_token}"}
    url = f"{PROGRESS_URL}/{snapshot_id}"

    elapsed = 0
    while elapsed < max_wait:
        resp = requests.get(url, headers=headers)

        if resp.status_code == 200:
            data = resp.json()
            status = data.get("status", "unknown")
            print(f"  Status: {status}")

            if status == "ready":
                return True
            elif status == "failed":
                print("Error: Scrape job failed.", file=sys.stderr)
                return False
        else:
            print(f"  Progress check returned {resp.status_code}: {resp.text}")

        time.sleep(poll_interval)
        elapsed += poll_interval

    print(f"Error: Timed out after {max_wait}s waiting for results.", file=sys.stderr)
    return False


def download_results(snapshot_id, api_token):
    """Download the scraped results."""
    headers = {"Authorization": f"Bearer {api_token}"}
    url = f"{SNAPSHOT_URL}/{snapshot_id}"
    params = {"format": "json"}

    resp = requests.get(url, headers=headers, params=params)

    if resp.status_code != 200:
        print(f"Error downloading results: {resp.status_code} - {resp.text}", file=sys.stderr)
        sys.exit(1)

    return resp.json()


def format_experience(experience_list):
    """Format work experience into a readable bio string."""
    if not experience_list:
        return "No work experience listed."

    lines = []
    for exp in experience_list:
        if isinstance(exp, dict):
            title = exp.get("title", exp.get("position", ""))
            company = exp.get("company", exp.get("company_name", ""))
            duration = exp.get("duration", "")
            start = exp.get("start_date", "")
            end = exp.get("end_date", "Present")
            location = exp.get("location", "")
            description = exp.get("description", "")

            parts = []
            if title and company:
                parts.append(f"{title} at {company}")
            elif title:
                parts.append(title)
            elif company:
                parts.append(company)

            date_str = ""
            if start and end:
                date_str = f"{start} - {end}"
            elif duration:
                date_str = duration
            if date_str:
                parts.append(f"({date_str})")

            if location:
                parts.append(f"[{location}]")

            line = " ".join(parts)
            if description:
                line += f"\n    {description}"

            lines.append(f"  - {line}")
        elif isinstance(exp, str):
            lines.append(f"  - {exp}")

    return "\n".join(lines)


def extract_profile_data(profile):
    """Extract relevant fields from a scraped profile."""
    name = profile.get("name", "Unknown")
    linkedin_url = profile.get("url") or profile.get("input_url", "")
    avatar = profile.get("avatar", "")
    about = profile.get("about", "")
    position = profile.get("position", "")
    current_company = profile.get("current_company", "")

    # Work experience can be in various fields
    experience = (
        profile.get("experience", [])
        or profile.get("work_experience", [])
        or profile.get("positions", [])
        or []
    )

    # Build bio section
    bio_parts = []
    if position and current_company:
        bio_parts.append(f"Current Role: {position} at {current_company}")
    elif position:
        bio_parts.append(f"Current Role: {position}")
    elif current_company:
        bio_parts.append(f"Current Company: {current_company}")

    if about:
        bio_parts.append(f"About: {about}")

    bio_parts.append(f"Work Experience:\n{format_experience(experience)}")

    # Education
    education = profile.get("education", [])
    if education:
        edu_lines = []
        for edu in education:
            if isinstance(edu, dict):
                school = edu.get("school", edu.get("institution", ""))
                degree = edu.get("degree", "")
                field = edu.get("field_of_study", edu.get("field", ""))
                parts = [p for p in [degree, field] if p]
                edu_str = f"{school}" + (f" - {', '.join(parts)}" if parts else "")
                edu_lines.append(f"  - {edu_str}")
            elif isinstance(edu, str):
                edu_lines.append(f"  - {edu}")
        if edu_lines:
            bio_parts.append(f"Education:\n" + "\n".join(edu_lines))

    return {
        "name": name,
        "linkedin_url": linkedin_url,
        "profile_picture": avatar,
        "bio": "\n".join(bio_parts),
    }


def write_output_csv(profiles, output_path):
    """Write extracted profile data to an output CSV."""
    fieldnames = ["name", "linkedin_url", "profile_picture", "bio"]

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for profile in profiles:
            writer.writerow(profile)

    print(f"\nResults written to: {output_path}")


def print_profiles(profiles):
    """Print profile results to stdout in a readable format."""
    for i, p in enumerate(profiles, 1):
        print(f"\n{'='*60}")
        print(f"Profile {i}: {p['name']}")
        print(f"{'='*60}")
        print(f"LinkedIn URL: {p['linkedin_url']}")
        print(f"Profile Picture: {p['profile_picture'] or 'Not available'}")
        print(f"\n--- Bio ---")
        print(p["bio"])


def main():
    parser = argparse.ArgumentParser(
        description="Scrape LinkedIn profiles using Bright Data API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s input.csv
  %(prog)s input.csv -o results.csv
  %(prog)s input.csv --poll-interval 15 --max-wait 900

Environment:
  BRIGHTDATA_API_TOKEN   Your Bright Data API token (required)
                         Get it from https://brightdata.com/cp/setting/users
        """,
    )
    parser.add_argument("input_csv", help="Path to CSV file containing LinkedIn URLs")
    parser.add_argument(
        "-o", "--output",
        default="linkedin_results.csv",
        help="Output CSV file path (default: linkedin_results.csv)",
    )
    parser.add_argument(
        "--poll-interval",
        type=int,
        default=10,
        help="Seconds between status checks (default: 10)",
    )
    parser.add_argument(
        "--max-wait",
        type=int,
        default=600,
        help="Maximum seconds to wait for results (default: 600)",
    )
    parser.add_argument(
        "--json-output",
        help="Also save raw API response to a JSON file",
    )

    args = parser.parse_args()

    # Get API token
    api_token = get_api_token()

    # Read URLs from CSV
    urls = read_linkedin_urls(args.input_csv)
    print(f"Found {len(urls)} LinkedIn URL(s) in {args.input_csv}")
    for url in urls:
        print(f"  - {url}")

    # Trigger the scrape
    snapshot_id = trigger_scrape(urls, api_token)

    # Wait for results
    print("\nWaiting for scrape to complete...")
    success = wait_for_results(snapshot_id, api_token, args.poll_interval, args.max_wait)

    if not success:
        sys.exit(1)

    # Download results
    print("\nDownloading results...")
    raw_results = download_results(snapshot_id, api_token)

    # Save raw JSON if requested
    if args.json_output:
        with open(args.json_output, "w", encoding="utf-8") as f:
            json.dump(raw_results, f, indent=2, ensure_ascii=False)
        print(f"Raw API response saved to: {args.json_output}")

    # Extract and format profile data
    if isinstance(raw_results, list):
        profiles = [extract_profile_data(p) for p in raw_results]
    elif isinstance(raw_results, dict) and "results" in raw_results:
        profiles = [extract_profile_data(p) for p in raw_results["results"]]
    else:
        profiles = [extract_profile_data(raw_results)]

    # Print results to stdout
    print_profiles(profiles)

    # Write output CSV
    write_output_csv(profiles, args.output)


if __name__ == "__main__":
    main()
