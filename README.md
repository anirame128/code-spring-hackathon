# 🚀 MCP Quick Check

**Pre-installation validation tool for MCP servers**

Validate MCP servers before installation to save time and avoid headaches. Get instant health scores and GitHub repository insights before you commit to installing an MCP server.

## Features

✅ **Registry Validation** - Check if server exists in official MCP registry  
✅ **GitHub Health Check** - Analyze repository health (stars, issues, activity)  
✅ **MCP Protocol Compliance** - Validate server compliance with MCP specifications  
✅ **Health Scoring** - Get a transparent 0-8 health score with detailed breakdown (always shown)  
✅ **Smart Recommendations** - Get actionable insights on server quality

## Quick Start

### Installation

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Mac/Linux
# or
venv\Scripts\activate  # On Windows

# Install dependencies
pip install -r requirements.txt
```

### GitHub API Rate Limits

By default, GitHub API allows **60 requests/hour** for unauthenticated requests. To bypass this limit and increase to **5,000 requests/hour**, set a GitHub Personal Access Token using a `.env` file:

**Using .env file (Recommended):**

1. Copy the example file:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` and add your token:
   ```bash
   GITHUB_TOKEN=your_github_personal_access_token_here
   ```

3. The `.env` file is automatically loaded when you run the tool.

**Alternative: Shell Environment Variable**

If you prefer to set it in your shell instead:

```bash
# Mac/Linux
export GITHUB_TOKEN="your_github_personal_access_token_here"

# Windows (PowerShell)
$env:GITHUB_TOKEN="your_github_personal_access_token_here"

# Windows (CMD)
set GITHUB_TOKEN=your_github_personal_access_token_here
```

**How to create a GitHub Personal Access Token:**
1. Go to GitHub Settings → Developer settings → Personal access tokens → Tokens (classic)
2. Click "Generate new token (classic)"
3. Give it a name (e.g., "MCP Quick Check")
4. Select scopes: **No scopes needed** (public repo access is available without authentication)
5. Click "Generate token"
6. Copy the token and add it to your `.env` file or set it as `GITHUB_TOKEN` environment variable

**Note:** The token is only used for API authentication to increase rate limits. No special permissions are required. The `.env` file is automatically ignored by git (via `.gitignore`).

### Usage

#### Command Line Interface

```bash
# Quick check a server (requires exact server name)
python app.py "ai.exa/exa"

# Get help
python app.py --help
```

#### Python API

```python
from src.quick_check import QuickCheck

# Check a server
checker = QuickCheck()
result = checker.check("ai.smithery/smithery-ai-slack")

# View results
print(f"Score: {result['overall_score']}/8.0")
print(f"Recommendation: {result['recommendation']}")
```

#### Test Individual Components

```bash
# Test registry checker
python src/validators/registry_checker.py

# Test GitHub checker
python src/validators/github_checker.py

```

### Example Output

```
============================================================
  MCP QUICK CHECK REPORT: slack
============================================================

✅ Registry: ai.smithery/smithery-ai-slack
   Description: Enable interaction with Slack workspaces...
   Version: 1.0.0
   Status: active

⭐ GitHub: 7.0/10
   Stars: 113
   Issues: 9
   Active: Yes


============================================================
Overall Score: 6.5/8.0
Recommendation: GOOD
============================================================
```

## What Gets Checked?

### 1. Registry Validation ✅
- Server exists in official MCP registry
- Version information
- Status (active/inactive)
- Latest version flag

### 2. GitHub Health ⭐
- Repository stars and forks
- Open issues count
- Last commit date
- Active maintenance status (90-day window)
- Health score (0-10)

### 3. MCP Protocol Compliance 🔍
- Schema validation
- Required fields check
- Transport type validation
- Protocol version compatibility
- Capabilities detection (tools, resources, prompts)

## Score Breakdown

Every check automatically shows how scores are calculated:

- **Registry score** (2.5 max): Based on server existence, version status, and active status
- **GitHub health score** (3.5 max): Scaled from 0-10 based on stars, issues, and activity
- **MCP compliance score** (2.0 max): Based on protocol compliance and required fields


## Project Structure

```
code-spring-hackathon/
├── app.py                  # CLI entry point
├── src/
│   ├── quick_check.py      # Main orchestrator (library)
│   └── validators/
│       ├── registry_checker.py    # Registry validation
│       ├── github_checker.py      # GitHub health analysis
│       └── mcp_compliance.py      # MCP protocol compliance
├── requirements.txt
└── README.md
```

## API Reference

### QuickCheck (Main Interface)

```python
from src.quick_check import QuickCheck

checker = QuickCheck()
result = checker.check("ai.smithery/smithery-ai-slack")
print(f"Overall Score: {result['overall_score']}/8.0")
print(f"Recommendation: {result['recommendation']}")
```

### RegistryChecker

```python
from src.validators.registry_checker import RegistryChecker

checker = RegistryChecker()
result = checker.check_server("slack")

if result['found']:
    print(f"Found: {result['name']}")
    print(f"GitHub: {result['github_url']}")
```

### GitHubChecker

```python
from src.validators.github_checker import GitHubChecker

checker = GitHubChecker()
result = checker.check_repo("https://github.com/owner/repo")

print(f"Health Score: {result['health_score']}/10")
print(f"Active: {result['is_active']}")
```

### MCPComplianceChecker

```python
from src.validators.mcp_compliance import MCPComplianceChecker

checker = MCPComplianceChecker()
result = checker.check_compliance(server_data)

print(f"Compliant: {result['compliant']}")
print(f"Score: {result['score']}/1.0")
```

## Health Score Breakdown

The health score (0-10) is calculated from:

- **Stars** (0-4 points): Popularity indicator
  - 1000+ stars: 4 points
  - 500-999: 3 points
  - 100-499: 2 points
  - 10-99: 1 point
- **Issues** (0-3 points): Maintenance quality (lower is better)
  - 0 issues: 3 points
  - 1-5: 2.5 points
  - 6-20: 2 points
  - 21-50: 1 point
- **Activity** (0-3 points): Recent updates (within 90 days)
  - Updated in last 90 days: 3 points

## Troubleshooting

**Issue**: `ModuleNotFoundError`
- **Fix**: Make sure you're in the virtual environment and dependencies are installed

**Issue**: `Connection timeout`
- **Fix**: Check internet connection. Registry and GitHub APIs require network access.

**Issue**: `GitHub rate limit`
- **Fix**: Add a GitHub token to `.env` file (optional, but increases rate limits)

## License

MIT
