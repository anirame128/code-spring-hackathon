"""
MCP Quick Check - Main orchestrator
Pre-installation validation tool for MCP servers
"""
from typing import Dict
import sys
import os

# Handle both relative imports (when used as module) and absolute imports (when run directly)
try:
    from .validators.registry_checker import RegistryChecker
    from .validators.github_checker import GitHubChecker
    from .validators.mcp_compliance import MCPComplianceChecker
except ImportError:
    # Running as standalone script - use absolute imports
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from src.validators.registry_checker import RegistryChecker
    from src.validators.github_checker import GitHubChecker
    from src.validators.mcp_compliance import MCPComplianceChecker


class QuickCheck:
    """Main interface for MCP Quick Check"""
    
    def __init__(self):
        """
        Initialize QuickCheck
        """
        self.registry = RegistryChecker()
        self.github = GitHubChecker()
        self.compliance = MCPComplianceChecker()
    
    def check(self, server_name: str) -> Dict:
        """
        Run complete validation check for an MCP server
        
        Args:
            server_name: Exact server name (e.g., "ai.smithery/smithery-ai-slack")
        
        Returns:
            Complete validation report with all checks
        """
        result = {
            'server_name': server_name,
            'registry': {},
            'github': {},
            'mcp_compliance': {},
            'additional_checks': {},
            'overall_score': 0.0,
            'score_breakdown': {},
            'recommendation': 'unknown'
        }
        
        # Step 1: Registry check
        reg_result = self.registry.check_server(server_name)
        result['registry'] = reg_result
        
        if not reg_result.get('found'):
            result['recommendation'] = 'not_found'
            return result
        
        # Step 2: GitHub check (if available)
        github_url = reg_result.get('github_url')
        if github_url:
            gh_result = self.github.check_repo(github_url)
            result['github'] = gh_result
            
            # Step 4: Additional quality checks (if GitHub available)
            # Pass GitHub check result to quality checks so it can reuse info
            additional_result = self.github.check_repo_quality(github_url, github_check_result=gh_result)
            result['additional_checks'] = additional_result
        else:
            result['github'] = {
                'exists': False,
                'error': 'No GitHub URL in registry'
            }
            result['additional_checks'] = {}
        
        # Step 3: MCP compliance check
        server_data = reg_result.get('server_data', {})
        if server_data:
            # Pass GitHub URL to compliance checker so it can fetch transport from config
            github_url = reg_result.get('github_url')
            compliance_result = self.compliance.check_compliance(server_data, github_url=github_url)
            result['mcp_compliance'] = compliance_result
        else:
            result['mcp_compliance'] = {
                'compliant': False,
                'score': 0.0,
                'issues': ['Server data not available for compliance check']
            }
        
        # Calculate overall score with transparency (scaled to 100 points)
        score_result = self._calculate_overall_score_detailed(
            reg_result,
            result.get('github', {}),
            result.get('mcp_compliance', {}),
            result.get('additional_checks', {})
        )
        result['overall_score'] = score_result['total']
        result['score_breakdown'] = score_result['breakdown']
        
        # Generate recommendation
        result['recommendation'] = self._generate_recommendation(result)
        
        return result
    
    def _calculate_overall_score_detailed(
        self,
        registry: Dict,
        github: Dict,
        compliance: Dict,
        additional: Dict
    ) -> Dict:
        """
        Calculate overall score with detailed breakdown (scaled to 100 points)
        
        New scoring breakdown (100 points total):
        - Registry: 20 points (20%)
        - GitHub Health: 35 points (35%)
        - MCP Compliance: 20 points (20%)
        - Additional Quality: 25 points (25%)
        
        Returns:
            {
                'total': float,
                'breakdown': {
                    'registry': {'score': float, 'max': float, 'details': Dict},
                    'github': {'score': float, 'max': float, 'details': Dict},
                    'compliance': {'score': float, 'max': float, 'details': Dict},
                    'additional': {'score': float, 'max': float, 'details': Dict}
                }
            }
        """
        breakdown = {}
        total = 0.0
        
        # Registry (20 points max)
        reg_score = 0.0
        reg_details = {}
        if registry.get('found'):
            reg_score += 8.0  # Base score for being found
            reg_details['found'] = True
            if registry.get('is_latest'):
                reg_score += 4.0
                reg_details['is_latest'] = True
            if registry.get('status') == 'active':
                reg_score += 4.0
                reg_details['status'] = 'active'
            if registry.get('status') == 'active' and registry.get('is_latest'):
                reg_score += 4.0  # Bonus for both
                reg_details['bonus'] = 'active_and_latest'
        else:
            reg_details['found'] = False
        
        breakdown['registry'] = {
            'score': reg_score,
            'max': 20.0,
            'details': reg_details
        }
        total += reg_score
        
        # GitHub Health (35 points max - scaled from 0-10)
        gh_score = 0.0
        gh_details = {}
        if github.get('exists'):
            gh_health = github.get('health_score', 0)
            gh_score = (gh_health / 10.0) * 35.0
            gh_details = {
                'health_score': gh_health,
                'stars': github.get('stars', 0),
                'issues': github.get('issues_open', 0),
                'is_active': github.get('is_active', False)
            }
        else:
            gh_details['error'] = github.get('error', 'Not available')
        
        breakdown['github'] = {
            'score': gh_score,
            'max': 35.0,
            'details': gh_details
        }
        total += gh_score
        
        # MCP Compliance (20 points max)
        comp_score = 0.0
        comp_details = {}
        if compliance.get('compliant'):
            comp_score = 20.0
        else:
            comp_score = compliance.get('score', 0.0) * 20.0  # Scale 0-1 to 0-20
        
        comp_details = {
            'compliant': compliance.get('compliant', False),
            'compliance_score': compliance.get('score', 0.0),
            'issues': compliance.get('issues', []),
            'capabilities': compliance.get('capabilities', {}),
            'transport': compliance.get('transport', 'unknown'),
            'protocol_version': compliance.get('protocol_version', 'unknown')
        }
        
        breakdown['compliance'] = {
            'score': comp_score,
            'max': 20.0,
            'details': comp_details
        }
        total += comp_score
        
        # Additional Quality Checks (25 points max - scaled from 0-10)
        add_score = 0.0
        add_details = {}
        if additional.get('quality_score', 0) > 0:
            add_quality = additional.get('quality_score', 0)
            add_score = (add_quality / 10.0) * 25.0
            add_details = {
                'quality_score': add_quality,
                'has_readme': additional.get('has_readme', False),
                'has_license': additional.get('has_license', False),
                'has_ci_cd': additional.get('has_ci_cd', False),
                'has_releases': additional.get('has_releases', False),
                'release_count': additional.get('release_count', 0),
                'has_examples': additional.get('has_examples', False),
                'has_docs': additional.get('has_docs', False),
                'has_contributing': additional.get('has_contributing', False),
                'has_security_policy': additional.get('has_security_policy', False)
            }
        else:
            add_details['error'] = 'Not available or no GitHub repository'
        
        breakdown['additional'] = {
            'score': add_score,
            'max': 25.0,
            'details': add_details
        }
        total += add_score
        
        return {
            'total': round(min(total, 100.0), 1),  # Max 100.0
            'breakdown': breakdown
        }
    
    def get_capabilities(self, result: Dict) -> Dict:
        """
        Extract capabilities (tools, resources, prompts) from check result
        
        Args:
            result: Result dictionary from check() method
        
        Returns:
            {
                'tools': int,
                'resources': int,
                'prompts': int,
                'total': int,
                'has_tools': bool,
                'has_resources': bool,
                'has_prompts': bool
            }
        """
        mcp_compliance = result.get('mcp_compliance', {})
        capabilities = mcp_compliance.get('capabilities', {})
        
        tools = capabilities.get('tools', 0)
        resources = capabilities.get('resources', 0)
        prompts = capabilities.get('prompts', 0)
        
        return {
            'tools': tools,
            'resources': resources,
            'prompts': prompts,
            'total': tools + resources + prompts,
            'has_tools': tools > 0,
            'has_resources': resources > 0,
            'has_prompts': prompts > 0
        }
    
    def _generate_recommendation(self, result: Dict) -> str:
        """Generate human-readable recommendation (scaled to 100 points)"""
        score = result.get('overall_score', 0)
        registry = result.get('registry', {})
        
        if not registry.get('found'):
            return 'not_found'
        
        # Enhanced recommendation logic (adjusted for max 100.0 score)
        if score >= 85:
            return 'excellent'
        elif score >= 75:
            return 'very_good'
        elif score >= 65:
            return 'good'
        elif score >= 50:
            return 'moderate'
        elif score >= 35:
            return 'poor'
        else:
            return 'very_poor'
    
    def format_report(self, result: Dict, detailed: bool = False) -> str:
        """
        Format validation result as a readable report with detailed field breakdown
        
        Args:
            result: Validation result
            detailed: Include score breakdown (always True for comprehensive output)
        
        Returns:
            Formatted string report
        """
        lines = []
        lines.append("=" * 70)
        lines.append(f"  MCP QUICK CHECK REPORT: {result['server_name']}")
        lines.append("=" * 70)
        
        # Registry Section - Show all fields
        reg = result.get('registry', {})
        lines.append(f"\n📋 REGISTRY CHECK (Max: 20 points)")
        lines.append("-" * 70)
        if reg.get('found'):
            lines.append(f"✅ Status: Found in registry")
            lines.append(f"   Name: {reg.get('name', 'N/A')}")
            lines.append(f"   Description: {reg.get('description', 'No description')}")
            lines.append(f"   Version: {reg.get('version', 'Unknown')}")
            lines.append(f"   Status: {reg.get('status', 'unknown')}")
            lines.append(f"   Is Latest: {'Yes' if reg.get('is_latest') else 'No'}")
            lines.append(f"   Published At: {reg.get('published_at', 'Unknown')}")
            lines.append(f"   GitHub URL: {reg.get('github_url', 'Not available')}")
            
            # Show registry scoring breakdown
            if detailed and result.get('score_breakdown', {}).get('registry'):
                reg_breakdown = result['score_breakdown']['registry']
                reg_details = reg_breakdown.get('details', {})
                lines.append(f"\n   Registry Scoring Breakdown:")
                if reg_details.get('found'):
                    lines.append(f"      ✓ Found in registry: +8.0 points")
                if reg_details.get('is_latest'):
                    lines.append(f"      ✓ Is latest version: +4.0 points")
                if reg_details.get('status') == 'active':
                    lines.append(f"      ✓ Active status: +4.0 points")
                if reg_details.get('bonus') == 'active_and_latest':
                    lines.append(f"      ✓ Bonus (active + latest): +4.0 points")
                lines.append(f"      → Total: {round(reg_breakdown.get('score', 0), 1)}/{reg_breakdown.get('max', 20.0)} points")
        else:
            lines.append(f"❌ Status: Not found in registry")
            lines.append(f"   Error: {reg.get('error', 'Unknown error')}")
            return "\n".join(lines)
        
        # GitHub Section - Show all fields
        gh = result.get('github', {})
        lines.append(f"\n⭐ GITHUB HEALTH CHECK (Max: 35 points)")
        lines.append("-" * 70)
        if gh.get('exists'):
            lines.append(f"✅ Status: Repository exists")
            lines.append(f"   URL: {gh.get('url', 'N/A')}")
            lines.append(f"   Stars: {gh.get('stars', 0):,}")
            lines.append(f"   Forks: {gh.get('forks', 0):,}")
            lines.append(f"   Open Issues: {gh.get('issues_open', 0)}")
            lines.append(f"   Last Commit: {gh.get('last_commit', 'Unknown')}")
            lines.append(f"   Is Active: {'Yes' if gh.get('is_active') else 'No'} (updated in last 90 days)")
            lines.append(f"   Archived: {'Yes' if gh.get('archived') else 'No'}")
            lines.append(f"   Default Branch: {gh.get('default_branch', 'Unknown')}")
            lines.append(f"   Language: {gh.get('language', 'Unknown')}")
            lines.append(f"   Health Score: {gh.get('health_score', 0)}/10.0")
            
            # Show GitHub health score breakdown
            if detailed:
                health_score = gh.get('health_score', 0)
                stars = gh.get('stars', 0)
                issues = gh.get('issues_open', 0)
                is_active = gh.get('is_active', False)
                archived = gh.get('archived', False)
                
                lines.append(f"\n   GitHub Health Score Breakdown (0-10):")
                if archived:
                    lines.append(f"      ✗ Archived repository: 0.0 points (penalty)")
                else:
                    # Stars contribution (updated thresholds)
                    if stars >= 5000:
                        lines.append(f"      ✓ Stars ({stars:,}): +4.0 points (≥5000)")
                    elif stars >= 2000:
                        lines.append(f"      ✓ Stars ({stars:,}): +3.5 points (≥2000)")
                    elif stars >= 1000:
                        lines.append(f"      ✓ Stars ({stars:,}): +3.0 points (≥1000)")
                    elif stars >= 500:
                        lines.append(f"      ✓ Stars ({stars:,}): +2.5 points (≥500)")
                    elif stars >= 200:
                        lines.append(f"      ✓ Stars ({stars:,}): +2.0 points (≥200)")
                    elif stars >= 100:
                        lines.append(f"      ✓ Stars ({stars:,}): +1.5 points (≥100)")
                    elif stars >= 50:
                        lines.append(f"      ✓ Stars ({stars:,}): +1.0 points (≥50)")
                    elif stars >= 10:
                        lines.append(f"      ✓ Stars ({stars:,}): +0.5 points (≥10)")
                    else:
                        lines.append(f"      - Stars ({stars:,}): +0.0 points (<10)")
                    
                    # Issues contribution (improved thresholds)
                    if issues == 0:
                        lines.append(f"      ✓ Issues ({issues}): +3.0 points (0 issues)")
                    elif issues <= 3:
                        lines.append(f"      ✓ Issues ({issues}): +2.5 points (≤3)")
                    elif issues <= 10:
                        lines.append(f"      ✓ Issues ({issues}): +2.0 points (≤10)")
                    elif issues <= 25:
                        lines.append(f"      ✓ Issues ({issues}): +1.5 points (≤25)")
                    elif issues <= 50:
                        lines.append(f"      - Issues ({issues}): +1.0 points (≤50)")
                    elif issues <= 100:
                        lines.append(f"      - Issues ({issues}): +0.5 points (≤100)")
                    else:
                        lines.append(f"      - Issues ({issues}): +0.0 points (>100)")
                    
                    # Active contribution
                    if is_active:
                        lines.append(f"      ✓ Active maintenance: +3.0 points (updated <90 days)")
                    else:
                        lines.append(f"      - Active maintenance: +0.0 points (not updated recently)")
                
                # Show scaled score
                if result.get('score_breakdown', {}).get('github'):
                    gh_breakdown = result['score_breakdown']['github']
                    lines.append(f"      → Health Score: {health_score}/10.0")
                    lines.append(f"      → Scaled to GitHub points: ({health_score}/10.0) × 35.0 = {round(gh_breakdown.get('score', 0), 2)}/{gh_breakdown.get('max', 35.0)} points")
        else:
            lines.append(f"⚠️  Status: {gh.get('error', 'Not available')}")
            if detailed and result.get('score_breakdown', {}).get('github'):
                gh_breakdown = result['score_breakdown']['github']
                lines.append(f"   → Score: {round(gh_breakdown.get('score', 0), 1)}/{gh_breakdown.get('max', 35.0)} points")
        
        # Additional Quality Checks Section
        add = result.get('additional_checks', {})
        lines.append(f"\n📚 ADDITIONAL QUALITY CHECKS (Max: 25 points)")
        lines.append("-" * 70)
        # Check if we have an error or if checks were actually performed
        # Note: empty dict {} is falsy, so check for error first
        # Handle partial checks (error but still some results) - check for monorepo error message
        if isinstance(add, dict) and add.get('error'):
            error_msg = add.get('error', '')
            # Check if this is a partial check (monorepo case) - even if quality_score is 0
            is_partial = 'monorepo' in error_msg.lower() or 'limited quality checks' in error_msg.lower()
            
            if is_partial:
                # Partial checks - show error but also show what we found (even if score is 0)
                lines.append(f"⚠️  Status: {error_msg}")
                lines.append(f"   Quality Score: {add.get('quality_score', 0)}/10.0 (partial - limited checks)")
                lines.append(f"   README: {'✓' if add.get('has_readme') else '✗'} (not checked)")
                lines.append(f"   License: {'✓' if add.get('has_license') else '✗'} (not checked)")
                lines.append(f"   CI/CD: {'✓' if add.get('has_ci_cd') else '✗'} (not checked)")
                lines.append(f"   Releases: {'✓' if add.get('has_releases') else '✗'} ({add.get('release_count', 0)} releases)")
                if add.get('latest_release_date'):
                    lines.append(f"   Latest Release: {add.get('latest_release_date')}")
                lines.append(f"   Examples: {'✓' if add.get('has_examples') else '✗'} (not checked)")
                lines.append(f"   Documentation: {'✓' if add.get('has_docs') else '✗'} (not checked)")
                lines.append(f"   Contributing Guide: {'✓' if add.get('has_contributing') else '✗'} (not checked)")
                lines.append(f"   Security Policy: {'✓' if add.get('has_security_policy') else '✗'} (not checked)")
                if detailed and result.get('score_breakdown', {}).get('additional'):
                    add_breakdown = result['score_breakdown']['additional']
                    lines.append(f"   → Scaled to Additional points: ({add.get('quality_score', 0)}/10.0) × 25.0 = {round(add_breakdown.get('score', 0), 2)}/{add_breakdown.get('max', 25.0)} points")
            else:
                # Error with no results (not a partial check)
                lines.append(f"⚠️  Status: {error_msg}")
                if detailed and result.get('score_breakdown', {}).get('additional'):
                    add_breakdown = result['score_breakdown']['additional']
                    lines.append(f"   → Score: {round(add_breakdown.get('score', 0), 1)}/{add_breakdown.get('max', 25.0)} points")
        elif isinstance(add, dict) and add.get('quality_score', 0) > 0:
            lines.append(f"✅ Status: Quality checks completed")
            lines.append(f"   Quality Score: {add.get('quality_score', 0)}/10.0")
            lines.append(f"   README: {'✓' if add.get('has_readme') else '✗'}")
            lines.append(f"   License: {'✓' if add.get('has_license') else '✗'}")
            lines.append(f"   CI/CD: {'✓' if add.get('has_ci_cd') else '✗'}")
            lines.append(f"   Releases: {'✓' if add.get('has_releases') else '✗'} ({add.get('release_count', 0)} releases)")
            if add.get('latest_release_date'):
                lines.append(f"   Latest Release: {add.get('latest_release_date')}")
            lines.append(f"   Examples: {'✓' if add.get('has_examples') else '✗'}")
            lines.append(f"   Documentation: {'✓' if add.get('has_docs') else '✗'}")
            lines.append(f"   Contributing Guide: {'✓' if add.get('has_contributing') else '✗'}")
            lines.append(f"   Security Policy: {'✓' if add.get('has_security_policy') else '✗'}")
            
            # Show quality score breakdown
            if detailed and result.get('score_breakdown', {}).get('additional'):
                add_breakdown = result['score_breakdown']['additional']
                add_details = add_breakdown.get('details', {})
                lines.append(f"\n   Quality Score Breakdown (0-10):")
                if add_details.get('has_readme'):
                    lines.append(f"      ✓ README: +1.5 points")
                if add_details.get('has_license'):
                    lines.append(f"      ✓ License: +1.0 point")
                if add_details.get('has_ci_cd'):
                    lines.append(f"      ✓ CI/CD: +1.5 points")
                if add_details.get('has_releases'):
                    lines.append(f"      ✓ Releases: +1.5 points")
                if add_details.get('has_examples'):
                    lines.append(f"      ✓ Examples: +1.0 point")
                if add_details.get('has_docs'):
                    lines.append(f"      ✓ Documentation: +1.0 point")
                if add_details.get('has_contributing'):
                    lines.append(f"      ✓ Contributing Guide: +0.5 points")
                if add_details.get('has_security_policy'):
                    lines.append(f"      ✓ Security Policy: +0.5 points")
                release_count = add_details.get('release_count', 0)
                if release_count >= 20:
                    lines.append(f"      ✓ Release Count Bonus ({release_count}): +1.5 points (≥20)")
                elif release_count >= 10:
                    lines.append(f"      ✓ Release Count Bonus ({release_count}): +1.0 point (≥10)")
                elif release_count >= 5:
                    lines.append(f"      ✓ Release Count Bonus ({release_count}): +0.5 points (≥5)")
                lines.append(f"      → Quality Score: {add.get('quality_score', 0)}/10.0")
                lines.append(f"      → Scaled to Additional points: ({add.get('quality_score', 0)}/10.0) × 25.0 = {round(add_breakdown.get('score', 0), 2)}/{add_breakdown.get('max', 25.0)} points")
        else:
            # No checks performed, empty result, or failed checks
            # Check for error first (even if add is empty dict)
            error_msg = None
            if isinstance(add, dict):
                error_msg = add.get('error')
            
            # Check if we have a GitHub check that succeeded but quality check failed/empty
            gh = result.get('github', {})
            if gh.get('exists') and (not add or not isinstance(add, dict) or (not add.get('error') and not add.get('quality_score', 0))):
                # GitHub check succeeded but quality check returned empty or failed - likely monorepo issue
                # Try to do a partial check manually
                lines.append(f"⚠️  Status: Repository exists but root contents not accessible (monorepo - limited quality checks)")
                lines.append(f"   Quality Score: 0.0/10.0 (partial - limited checks)")
                lines.append(f"   README: ✗ (not checked)")
                lines.append(f"   License: ✗ (not checked)")
                lines.append(f"   CI/CD: ✗ (not checked)")
                lines.append(f"   Releases: ✗ (not checked)")
                lines.append(f"   Examples: ✗ (not checked)")
                lines.append(f"   Documentation: ✗ (not checked)")
                lines.append(f"   Contributing Guide: ✗ (not checked)")
                lines.append(f"   Security Policy: ✗ (not checked)")
                if detailed and result.get('score_breakdown', {}).get('additional'):
                    add_breakdown = result['score_breakdown']['additional']
                    lines.append(f"   → Score: {round(add_breakdown.get('score', 0), 1)}/{add_breakdown.get('max', 25.0)} points")
            elif error_msg:
                lines.append(f"⚠️  Status: {error_msg}")
            elif not add or (isinstance(add, dict) and not add.get('quality_score', 0) and not add.get('error')):
                lines.append(f"⚠️  Status: Not available or no GitHub repository")
            else:
                # Has add dict but no error and quality_score is 0
                lines.append(f"⚠️  Status: Quality checks completed but no quality indicators found")
            if detailed and result.get('score_breakdown', {}).get('additional'):
                add_breakdown = result['score_breakdown']['additional']
                lines.append(f"   → Score: {round(add_breakdown.get('score', 0), 1)}/{add_breakdown.get('max', 25.0)} points")
        
        # MCP Compliance Section - Show all fields
        comp = result.get('mcp_compliance', {})
        lines.append(f"\n🔍 MCP COMPLIANCE CHECK (Max: 20 points)")
        lines.append("-" * 70)
        if comp:
            lines.append(f"{'✅' if comp.get('compliant') else '⚠️'} Status: {'Compliant' if comp.get('compliant') else 'Non-compliant'}")
            lines.append(f"   Compliance Score: {comp.get('score', 0)}/1.0")
            protocol_version = comp.get('protocol_version', 'unknown')
            transport = comp.get('transport', 'unknown')
            lines.append(f"   Protocol Version: {protocol_version}")
            if protocol_version == 'unknown':
                lines.append(f"      ℹ️  Note: Protocol version not in registry metadata (check server config)")
            lines.append(f"   Transport: {transport}")
            if transport == 'stdio':
                # Check if this was explicitly found or defaulted
                # If it's stdio and we couldn't find it explicitly, it's a reasonable default
                lines.append(f"      ℹ️  Note: stdio transport (default for MCP servers)")
            
            # Show capabilities
            capabilities = comp.get('capabilities', {})
            tools_count = capabilities.get('tools', 0)
            resources_count = capabilities.get('resources', 0)
            prompts_count = capabilities.get('prompts', 0)
            total_caps = tools_count + resources_count + prompts_count
            
            lines.append(f"   Capabilities:")
            lines.append(f"      - Tools: {tools_count}")
            lines.append(f"      - Resources: {resources_count}")
            lines.append(f"      - Prompts: {prompts_count}")
            if total_caps == 0:
                lines.append(f"      ℹ️  Note: Capabilities not found in registry metadata (may be defined at runtime)")
            
            # Show issues
            issues_list = comp.get('issues', [])
            if issues_list:
                lines.append(f"   Issues Found ({len(issues_list)}):")
                for issue in issues_list:
                    lines.append(f"      ✗ {issue}")
            else:
                lines.append(f"   Issues: None (fully compliant)")
            
            # Show compliance scoring breakdown
            if detailed and result.get('score_breakdown', {}).get('compliance'):
                comp_breakdown = result['score_breakdown']['compliance']
                comp_details = comp_breakdown.get('details', {})
                lines.append(f"\n   Compliance Scoring Breakdown:")
                if comp_details.get('compliant'):
                    lines.append(f"      ✓ Fully compliant: 20.0 points")
                else:
                    base_score = comp_details.get('compliance_score', 0)
                    lines.append(f"      - Compliance score: {base_score}/1.0")
                    lines.append(f"      - Scaled to compliance points: {base_score} × 20.0 = {round(comp_breakdown.get('score', 0), 2)}/20.0 points")
        else:
            lines.append(f"⚠️  Status: Compliance check not available")
        
        # Detailed Score Breakdown
        if detailed and result.get('score_breakdown'):
            lines.append(f"\n📊 DETAILED SCORE BREAKDOWN")
            lines.append("-" * 70)
            breakdown = result['score_breakdown']
            for category, data in breakdown.items():
                score = data.get('score', 0)
                max_score = data.get('max', 0)
                score_rounded = round(score, 2)
                percentage = (score / max_score * 100) if max_score > 0 else 0
                lines.append(f"   {category.upper()}: {score_rounded}/{max_score} points ({percentage:.1f}%)")
        
        # Overall Summary
        score = result.get('overall_score', 0)
        recommendation = result.get('recommendation', 'unknown')
        percentage = (score / 100.0 * 100) if score > 0 else 0
        lines.append(f"\n{'='*70}")
        lines.append(f"📈 OVERALL SCORE: {score}/100.0 ({percentage:.1f}%)")
        lines.append(f"💡 RECOMMENDATION: {recommendation.upper().replace('_', ' ')}")
        lines.append("=" * 70)
        
        return "\n".join(lines)


# CLI functionality moved to app.py
# This module is now a library - use app.py for CLI access
