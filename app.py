#!/usr/bin/env python3
"""
MCP Quick Check - CLI Application
Pre-installation validation tool for MCP servers
"""
import sys
import argparse

from src.quick_check import QuickCheck


def main():
    parser = argparse.ArgumentParser(
        description='MCP Quick Check - Validate MCP servers before installation',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Single server check
  python app.py "ai.exa/exa"
        """
    )
    
    # Main argument: server name
    parser.add_argument(
        'server_name',
        type=str,
        help='Exact server name to validate (e.g., "ai.smithery/smithery-ai-slack")'
    )
    
    args = parser.parse_args()
    
    # Initialize checker
    checker = QuickCheck()
    
    # Single server check
    result = checker.check(args.server_name)
    
    # Output (always detailed report)
    print(checker.format_report(result, detailed=True))
    
    # Exit codes
    if not result.get('registry', {}).get('found'):
        return 1
    elif result.get('overall_score', 0) < 4:
        return 2  # Low score warning
    else:
        return 0


if __name__ == "__main__":
    sys.exit(main())
