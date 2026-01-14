# 🚀 MCP Quick Check

**Pre-installation validation tool for MCP servers**

Validate MCP servers before installation with instant health scores and repository insights.

## Features

✅ **Registry Validation** - Check if server exists in official MCP registry  
✅ **GitHub Health Check** - Analyze repository health (stars, issues, activity)  
✅ **MCP Protocol Compliance** - Validate server compliance with MCP specifications  
✅ **Quality Checks** - README, license, CI/CD, releases, docs, examples, security policy  
✅ **Health Scoring** - Transparent 0-100 score with detailed breakdown  
✅ **Smart Recommendations** - Actionable insights on server quality

## Quick Start

### Installation

```bash
python -m venv venv
source venv/bin/activate  # Mac/Linux
# or venv\Scripts\activate  # Windows
pip install -r requirements.txt
```

### GitHub API Token (Optional)

For higher rate limits (5,000/hour vs 60/hour), create a `.env` file:

```bash
GITHUB_TOKEN=your_github_personal_access_token_here
```

Create token at: GitHub Settings → Developer settings → Personal access tokens → Tokens (classic)  
**No scopes needed** - public repo access works without authentication.

### Usage

```bash
# Check a server (requires exact server name)
python app.py "ai.exa/exa"
```

```python
from src.quick_check import QuickCheck

checker = QuickCheck()
result = checker.check("ai.smithery/smithery-ai-slack")
print(f"Score: {result['overall_score']}/100.0")
print(checker.format_report(result, detailed=True))
```

## What Gets Checked?

**Registry** (20 pts): Existence, version, status, latest flag  
**GitHub Health** (35 pts): Stars, issues, activity, health score (0-10)  
**MCP Compliance** (20 pts): Schema, required fields, transport, protocol version, capabilities  
**Quality** (25 pts): README, license, CI/CD, releases, docs, examples, contributing guide, security policy

## Score Breakdown (100 points total)

- **Registry** (20): Found (8) + Latest (4) + Active (4) + Bonus (4)
- **GitHub** (35): Scaled from health score (stars 0-4, issues 0-3, activity 0-3)
- **Compliance** (20): Fully compliant (20) or scaled from 0-1.0
- **Quality** (25): Scaled from quality score (README 1.5, License 1.0, CI/CD 1.5, Releases 1.5, Examples 1.0, Docs 1.0, Contributing 0.5, Security 0.5, Release bonus up to 1.5)

## Recommendations

- **Excellent** (85-100): High-quality server with strong compliance
- **Very Good** (75-84): Good server with minor improvements needed
- **Good** (65-74): Decent server with some quality indicators
- **Moderate** (50-64): Significant gaps in quality or compliance
- **Poor** (35-49): Major issues or missing critical components
- **Very Poor** (<35): Severe problems or not found

## Example Output

```
======================================================================
  MCP QUICK CHECK REPORT: ai.smithery/smithery-ai-slack
======================================================================

📋 REGISTRY CHECK (Max: 20 points)
✅ Found in registry | Version: 1.0.0 | Status: active | Latest: Yes

⭐ GITHUB HEALTH CHECK (Max: 35 points)
✅ Repository exists | Stars: 113 | Issues: 9 | Active: Yes | Health: 7.0/10.0

📚 QUALITY CHECKS (Max: 25 points)
✅ README ✓ | License ✓ | CI/CD ✓ | Releases ✓ (5) | Examples ✓ | Docs ✓

🔍 MCP COMPLIANCE (Max: 20 points)
✅ Compliant | Protocol: 2024-11-05 | Transport: stdio | Tools: 5, Resources: 2

📊 SCORE BREAKDOWN
   Registry: 20.0/20.0 | GitHub: 24.5/35.0 | Compliance: 20.0/20.0 | Quality: 21.25/25.0

📈 OVERALL SCORE: 85.75/100.0 (85.8%) | 💡 RECOMMENDATION: EXCELLENT
======================================================================
```

## API Reference

```python
from src.quick_check import QuickCheck
from src.validators.registry_checker import RegistryChecker
from src.validators.github_checker import GitHubChecker
from src.validators.mcp_compliance import MCPComplianceChecker

# Main interface
checker = QuickCheck()
result = checker.check("server-name")
print(checker.format_report(result, detailed=True))

# Individual validators
registry = RegistryChecker()
github = GitHubChecker()
compliance = MCPComplianceChecker()
```

## Troubleshooting

- **ModuleNotFoundError**: Activate virtual environment and install dependencies
- **Connection timeout**: Check internet connection
- **GitHub rate limit**: Add `GITHUB_TOKEN` to `.env` file
- **Monorepo warning**: Expected for monorepos - partial quality checks will run

## License

MIT
