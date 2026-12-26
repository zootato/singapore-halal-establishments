# Singapore Halal Establishments

Automated daily-updated database of halal-certified establishments in Singapore from MUIS (Majlis Ugama Islam Singapura).

**Unofficial:** this project is not run or endorsed by MUIS. Always check the [MUIS directory](https://halal.muis.gov.sg/halal/establishments) before you rely on a listing.

## 📊 Data Access

- **CSV**: [halal_establishments.csv](halal_establishments.csv) - Direct download
- **JSON**: [halal_establishments.json](halal_establishments.json) - For developers
- **Web Interface**: [View interactive table](https://zootato.github.io/singapore-halal-establishments/)

## 📈 Statistics

- **Total Establishments**: 4745
- **Last Updated**: 2026-12-26
- **Data Source**: [MUIS Halal Directory](https://halal.muis.gov.sg/halal/establishments)

## 🔄 Automated Updates

This repository updates every morning (Singapore Time) using GitHub Actions:

1. **Search by postal code**: MUIS returns at most 200 results per search, so the scraper goes through every postal code prefix and narrows it when it hits that limit
2. **Deduplication**: One entry per certificate number
3. **Safety check**: Nothing is saved when a search keeps failing or more than 5% of the list disappears at once
4. **Multi-format Export**: CSV, JSON, and web interface
5. **Statistics Tracking**: Metadata about types and schemes

## 📋 Data Schema

```json
{
  "name": "Restaurant Name",
  "address": "Full address with postal code",
  "type": "Restaurant/Hawker/Snack Bar / Bakery/etc",
  "number": "MUIS certification number",
  "scheme": "Certification scheme type",
  "id": "MUIS id, not unique: use number to identify an entry",
  "postal": "Postal code"
}
```

### Locations

[postal_locations.json](postal_locations.json) maps postal codes to `[latitude, longitude]`. It covers most but not all of them and is updated weekly. The coordinates are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the [ODbL](https://opendatacommons.org/licenses/odbl/).

## 🛠 API Usage

### Direct CSV Access
```
https://raw.githubusercontent.com/zootato/singapore-halal-establishments/main/halal_establishments.csv
```

### JSON Endpoint
```
https://raw.githubusercontent.com/zootato/singapore-halal-establishments/main/halal_establishments.json
```

### Python Example
```python
import pandas as pd

# Load data directly from GitHub
url = "https://raw.githubusercontent.com/zootato/singapore-halal-establishments/main/halal_establishments.csv"
df = pd.read_csv(url)

# Filter by establishment type
restaurants = df[df['type'] == 'Restaurant']
hawkers = df[df['type'] == 'Hawker']

# Search by location
jurong_food = df[df['address'].str.contains('Jurong', case=False)]
```

### JavaScript Example
```javascript
// Fetch all establishments
const response = await fetch('https://raw.githubusercontent.com/zootato/singapore-halal-establishments/main/halal_establishments.json');
const establishments = await response.json();

// Filter by type
const bakeries = establishments.filter(est => est.type === 'Snack Bar / Bakery');

// Search by name
const searchTerm = 'chicken';
const results = establishments.filter(est =>
  est.name.toLowerCase().includes(searchTerm)
);
```

## 📊 Web Interface Features

The included web interface provides:

- **Live Search**: Filter by name or address
- **Near Me**: Sort by distance from you. Your location stays on your device
- **Category Filters**: Filter by establishment type and certification scheme
- **Responsive Design**: Works on desktop and mobile
- **Pagination**: Easy browsing of large dataset
- **Download Options**: Direct CSV/JSON downloads
- **Statistics Dashboard**: Live counts and updates

## 🚀 Setup Instructions

1. **Fork this repository**
2. **Enable GitHub Pages** in repository settings
3. **Update README** with your GitHub username in URLs
4. **Run initial scrape** (optional - will run automatically)

The GitHub Action will handle daily updates automatically.

## 🤝 Contributing

- **Issues**: Report problems or suggestions via [GitHub Issues](../../issues)
- **Manual Updates**: Trigger workflow manually if needed
- **Tests**: `python -m unittest discover tests`
- **Improvements**: Submit pull requests for enhancements

## ⚡ Performance

- **Daily Updates**: Every morning via GitHub Actions
- **Fast Loading**: Optimized JSON/CSV formats
- **CDN Delivery**: Fast global access via GitHub Pages

## ⚖️ Legal

- **Code**: [MIT License](LICENSE)
- **Data Source**: MUIS public halal directory. The license covers the code, not the MUIS listings
- **Purpose**: Educational and research use
- **Updates**: Automated, respectful of source servers
- **Contact MUIS**: For certification questions, contact [MUIS directly](https://www.muis.gov.sg/)

---

*🤖 Automated by GitHub Actions • Updated every morning*