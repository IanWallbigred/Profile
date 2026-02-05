# LinkedIn Profile Scraper (Bright Data)

Scrapes LinkedIn profiles using the [Bright Data Web Scraper API](https://brightdata.com/products/web-scraper/linkedin) and extracts **profile pictures** and **work experience bios** from a CSV of LinkedIn URLs.

## Setup

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Set your Bright Data API token:

```bash
export BRIGHTDATA_API_TOKEN='your_token_here'
```

Get your token from [Bright Data Settings](https://brightdata.com/cp/setting/users).

## Usage

```bash
python linkedin_scraper.py input.csv
```

### Arguments

| Argument | Description |
|---|---|
| `input.csv` | CSV file with LinkedIn profile URLs |
| `-o`, `--output` | Output CSV path (default: `linkedin_results.csv`) |
| `--poll-interval` | Seconds between status checks (default: 10) |
| `--max-wait` | Max seconds to wait for results (default: 600) |
| `--json-output` | Save raw API response to a JSON file |

### Examples

```bash
# Basic usage
python linkedin_scraper.py profiles.csv

# Custom output file
python linkedin_scraper.py profiles.csv -o scraped_profiles.csv

# Save raw JSON response for debugging
python linkedin_scraper.py profiles.csv --json-output raw_data.json
```

## Input CSV Format

The input CSV should contain LinkedIn profile URLs. The scraper auto-detects the URL column by looking for columns named `url`, `linkedin_url`, `linkedin`, `profile_url`, or `link`. Single-column CSVs with just URLs also work.

```csv
url
https://www.linkedin.com/in/satya-nadella/
https://www.linkedin.com/in/woz/
```

## Output

The scraper produces:

1. **Console output** with formatted profile data
2. **CSV file** (`linkedin_results.csv`) with columns:
   - `name` - Full name
   - `linkedin_url` - Profile URL
   - `profile_picture` - Avatar/profile image URL
   - `bio` - Work experience, current role, about section, and education

## Notes

- Requires an active Bright Data account with Web Scraper API access
- Private LinkedIn profiles cannot be scraped
- Some profiles may take several minutes to process
- Results are available for 16 days after collection on Bright Data's servers
