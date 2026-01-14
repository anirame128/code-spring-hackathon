"""
GitHub Checker - Analyzes GitHub repository health and quality
Combined health checks and additional quality checks
Enhanced with async support and caching
"""
import os
import requests
from typing import Dict, Optional
from datetime import datetime, timezone

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv not installed, skip

try:
    import aiohttp
    ASYNC_AVAILABLE = True
except ImportError:
    ASYNC_AVAILABLE = False


class GitHubChecker:
    """Check GitHub repo health"""
    
    def __init__(self):
        self.api_base = "https://api.github.com"
        self.headers = {'Accept': 'application/vnd.github.v3+json'}
        
        # Add GitHub Personal Access Token if available (increases rate limit from 60 to 5000/hour)
        github_token = os.getenv('GITHUB_TOKEN') or os.getenv('GITHUB_PAT')
        if github_token:
            self.headers['Authorization'] = f'token {github_token}'
    
    def check_repo(self, github_url: str) -> Dict:
        """
        Analyze GitHub repository
        
        Args:
            github_url: Full GitHub URL (e.g., "https://github.com/owner/repo")
        
        Returns:
            {
                'exists': bool,
                'stars': int,
                'forks': int,
                'issues_open': int,
                'last_commit': str,
                'is_active': bool,
                'health_score': float (0-10),
                'url': str,
                'error': str (if exists=False)
            }
        """
        if not github_url:
            return {
                'exists': False,
                'error': 'No GitHub URL provided'
            }
        
        try:
            # Extract owner/repo from URL
            owner, repo = self._parse_github_url(github_url)
            if not owner or not repo:
                return {
                    'exists': False,
                    'error': 'Invalid GitHub URL format'
                }
            
            # GitHub API call
            api_url = f"{self.api_base}/repos/{owner}/{repo}"
            response = requests.get(api_url, headers=self.headers, timeout=10)
            
            if response.status_code == 404:
                return {
                    'exists': False,
                    'error': 'Repository not found'
                }
            
            response.raise_for_status()
            data = response.json()
            
            # Parse data
            stars = data.get('stargazers_count', 0)
            forks = data.get('forks_count', 0)
            open_issues = data.get('open_issues_count', 0)
            
            # Check last commit
            last_push = data.get('pushed_at', '')
            is_active = self._check_if_active(last_push)
            
            # Get additional metrics
            default_branch = data.get('default_branch', 'main')
            archived = data.get('archived', False)
            
            # Calculate health score
            health_score = self._calculate_health_score(
                stars, open_issues, is_active, archived
            )
            
            result = {
                'exists': True,
                'stars': stars,
                'forks': forks,
                'issues_open': open_issues,
                'last_commit': last_push[:10] if last_push else 'Unknown',
                'is_active': is_active,
                'archived': archived,
                'health_score': health_score,
                'url': github_url,
                'default_branch': default_branch,
                'language': data.get('language', 'Unknown')
            }
            
            return result
            
        except requests.Timeout:
            return {
                'exists': False,
                'error': 'GitHub API timeout - try again later'
            }
        except requests.HTTPError as e:
            if e.response.status_code == 403:
                return {
                    'exists': False,
                    'error': 'GitHub API rate limit exceeded'
                }
            return {
                'exists': False,
                'error': f'GitHub API error: {e.response.status_code}'
            }
        except requests.RequestException as e:
            return {
                'exists': False,
                'error': f'GitHub connection failed: {str(e)}'
            }
        except Exception as e:
            return {
                'exists': False,
                'error': f'Unexpected error: {str(e)}'
            }
    
    async def check_repo_async(self, github_url: str) -> Dict:
        """
        Async version of check_repo
        
        Args:
            github_url: Full GitHub URL
        
        Returns:
            Same as check_repo
        """
        if not ASYNC_AVAILABLE:
            return self.check_repo(github_url)
        
        if not github_url:
            return {
                'exists': False,
                'error': 'No GitHub URL provided'
            }
        
        try:
            owner, repo = self._parse_github_url(github_url)
            if not owner or not repo:
                return {
                    'exists': False,
                    'error': 'Invalid GitHub URL format'
                }
            
            api_url = f"{self.api_base}/repos/{owner}/{repo}"
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    api_url,
                    headers=self.headers,
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as response:
                    if response.status == 404:
                        return {
                            'exists': False,
                            'error': 'Repository not found'
                        }
                    
                    response.raise_for_status()
                    data = await response.json()
                    
                    stars = data.get('stargazers_count', 0)
                    forks = data.get('forks_count', 0)
                    open_issues = data.get('open_issues_count', 0)
                    last_push = data.get('pushed_at', '')
                    is_active = self._check_if_active(last_push)
                    archived = data.get('archived', False)
                    
                    health_score = self._calculate_health_score(
                        stars, open_issues, is_active, archived
                    )
                    
                    result = {
                        'exists': True,
                        'stars': stars,
                        'forks': forks,
                        'issues_open': open_issues,
                        'last_commit': last_push[:10] if last_push else 'Unknown',
                        'is_active': is_active,
                        'archived': archived,
                        'health_score': health_score,
                        'url': github_url,
                        'default_branch': data.get('default_branch', 'main'),
                        'language': data.get('language', 'Unknown')
                    }
                    
                    return result
        except Exception as e:
            return {
                'exists': False,
                'error': f'Async GitHub check failed: {str(e)}'
            }
    
    def _parse_github_url(self, url: str) -> tuple:
        """
        Extract owner and repo from GitHub URL
        
        Returns:
            (owner, repo) or (None, None) if invalid
        """
        if not url:
            return (None, None)
        
        # Clean up URL
        url = url.strip()
        if url.startswith('git+'):
            url = url[4:]
        if url.endswith('.git'):
            url = url[:-4]
        if not url.startswith('http'):
            url = f"https://{url}"
        
        # Extract owner/repo
        try:
            if 'github.com' in url:
                parts = url.split('github.com/')[-1].split('/')
                if len(parts) >= 2:
                    return (parts[0], parts[1])
        except:
            pass
        
        return (None, None)
    
    def _check_if_active(self, last_push: str) -> bool:
        """
        Check if repo is actively maintained (updated in last 90 days)
        
        Args:
            last_push: ISO format datetime string
        
        Returns:
            True if updated within last 90 days
        """
        if not last_push:
            return False
        
        try:
            # Parse ISO format (GitHub uses: 2024-01-15T10:30:00Z)
            last_date = datetime.fromisoformat(last_push.replace('Z', '+00:00'))
            now = datetime.now(timezone.utc)
            days_ago = (now - last_date).days
            return days_ago < 90
        except Exception:
            return False
    
    def _calculate_health_score(
        self, 
        stars: int, 
        issues: int, 
        is_active: bool,
        archived: bool
    ) -> float:
        """
        Calculate health score (0-10)
        
        Improved scoring with more reasonable thresholds:
        - Stars: 0-4 points (popularity) - more granular thresholds
        - Low issues: 0-3 points (maintenance quality) - better ratio consideration
        - Active: 3 points (recent updates)
        - Archived: 0 points (penalty)
        """
        if archived:
            return 0.0  # Archived repos get 0
        
        score = 0.0
        
        # Stars (0-4 points) - popularity indicator with more granular thresholds
        if stars >= 5000:
            score += 4.0
        elif stars >= 2000:
            score += 3.5
        elif stars >= 1000:
            score += 3.0
        elif stars >= 500:
            score += 2.5
        elif stars >= 200:
            score += 2.0
        elif stars >= 100:
            score += 1.5
        elif stars >= 50:
            score += 1.0
        elif stars >= 10:
            score += 0.5
        
        # Issues (0-3 points) - consider ratio of issues to stars for better scoring
        # Lower is better, but also consider if repo is popular (more stars = more issues expected)
        if stars > 0:
            issue_ratio = issues / stars
        else:
            issue_ratio = issues  # If no stars, use absolute count
        
        if issues == 0:
            score += 3.0
        elif issues <= 3:
            score += 2.5
        elif issues <= 10:
            score += 2.0
        elif issues <= 25:
            score += 1.5
        elif issues <= 50:
            score += 1.0
        elif issues <= 100:
            score += 0.5
        # For very popular repos, consider ratio
        elif stars >= 1000 and issue_ratio < 0.1:  # Less than 10% issue ratio
            score += 1.0
        elif stars >= 500 and issue_ratio < 0.15:  # Less than 15% issue ratio
            score += 0.5
        
        # Active maintenance (0-3 points)
        if is_active:
            score += 3.0
        
        return round(min(score, 10.0), 1)
    
    def check_repo_quality(self, github_url: str, github_check_result: Optional[Dict] = None) -> Dict:
        """
        Check additional quality indicators for a GitHub repository
        
        Args:
            github_url: Full GitHub URL
            github_check_result: Optional result from check_repo to reuse parsed info
        
        Returns:
            {
                'has_readme': bool,
                'has_license': bool,
                'has_ci_cd': bool,
                'has_releases': bool,
                'release_count': int,
                'latest_release_date': str,
                'has_examples': bool,
                'has_docs': bool,
                'has_contributing': bool,
                'has_security_policy': bool,
                'quality_score': float (0-10),
                'details': Dict
            }
        """
        if not github_url:
            return self._empty_quality_result()
        
        try:
            owner, repo = self._parse_github_url(github_url)
            if not owner or not repo:
                return self._empty_quality_result()
            
            # If we have a successful GitHub check result, we know the repo exists
            # Use this to handle monorepo cases more gracefully
            repo_exists = False
            if github_check_result and github_check_result.get('exists'):
                repo_exists = True
            
            # Get repository contents
            # For monorepos, we need to check if the repo is accessible
            contents_url = f"{self.api_base}/repos/{owner}/{repo}/contents"
            response = requests.get(contents_url, headers=self.headers, timeout=10)
            
            if response.status_code != 200:
                # If we know the repo exists from GitHub check, try to get partial info
                # (releases, etc. that don't require contents endpoint)
                if repo_exists and response.status_code == 404:
                    # Repo exists but contents endpoint failed - likely a monorepo
                    # Still try to get releases and other info that doesn't need contents
                    return self._check_repo_quality_partial(owner, repo)
                
                # Otherwise, check if repo exists at all (for 404 errors)
                if response.status_code == 404:
                    # Check if repo exists at all - if it does, it's likely a monorepo
                    repo_info_url = f"{self.api_base}/repos/{owner}/{repo}"
                    try:
                        repo_info_response = requests.get(repo_info_url, headers=self.headers, timeout=10)
                        if repo_info_response.status_code == 200:
                            # Repo exists but contents endpoint failed - try partial checks
                            return self._check_repo_quality_partial(owner, repo)
                    except Exception:
                        pass  # If check fails, continue to error
                    
                    # Repo doesn't exist or check failed
                    result = self._empty_quality_result()
                    result['error'] = 'Repository contents not accessible (may be private or empty)'
                    return result
                elif response.status_code == 403:
                    result = self._empty_quality_result()
                    result['error'] = 'GitHub API rate limit or access denied'
                    return result
                else:
                    result = self._empty_quality_result()
                    result['error'] = f'GitHub API error: {response.status_code}'
                    return result
            
            contents = response.json()
            
            # Handle both file listings (array) and single file responses
            if isinstance(contents, list):
                # Directory listing - extract file and directory names
                file_names = [item.get('name', '').lower() for item in contents if item.get('type') == 'file']
                dir_names = [item.get('name', '').lower() for item in contents if item.get('type') == 'dir']
                
                # If contents endpoint returned 200 but no files found (only dirs or empty),
                # this is likely a monorepo structure - do partial checks instead
                # BUT: if we have files, continue with normal checks (even if it's a monorepo with root files)
                if len(file_names) == 0 and len(dir_names) > 0:
                    # Root has only directories, no files - likely monorepo
                    return self._check_repo_quality_partial(owner, repo)
                elif len(file_names) == 0 and len(dir_names) == 0:
                    # Empty root - also try partial checks
                    return self._check_repo_quality_partial(owner, repo)
                # If we have files, continue with normal processing (check for README, LICENSE, etc.)
            else:
                # Single file response (shouldn't happen for /contents, but handle it)
                file_names = []
                dir_names = []
            
            # Check for README
            has_readme = any(name.startswith('readme') for name in file_names)
            
            # Check for LICENSE
            has_license = any(name.startswith('license') for name in file_names)
            
            # Check for CI/CD (GitHub Actions)
            has_ci_cd = '.github' in dir_names
            if has_ci_cd:
                # Check if workflows exist
                try:
                    workflows_url = f"{self.api_base}/repos/{owner}/{repo}/contents/.github/workflows"
                    workflows_response = requests.get(workflows_url, headers=self.headers, timeout=10)
                    has_ci_cd = workflows_response.status_code == 200 and len(workflows_response.json()) > 0
                except Exception:
                    # If workflows check fails, just mark as no CI/CD
                    has_ci_cd = False
            
            # Check for docs folder
            has_docs = 'docs' in dir_names or 'documentation' in dir_names
            
            # Check for examples
            has_examples = any(name in ['examples', 'example', 'samples', 'sample'] for name in dir_names)
            
            # Check for contributing guide
            has_contributing = any(name.startswith('contributing') for name in file_names)
            
            # Check for security policy
            has_security_policy = 'security.md' in file_names or '.github/security.md' in file_names
            
            # Get releases
            has_releases = False
            release_count = 0
            latest_release_date = None
            try:
                releases_url = f"{self.api_base}/repos/{owner}/{repo}/releases"
                releases_response = requests.get(releases_url, headers=self.headers, timeout=10)
                
                if releases_response.status_code == 200:
                    releases = releases_response.json()
                    release_count = len(releases)
                    has_releases = release_count > 0
                    if releases:
                        latest_release_date = releases[0].get('published_at', '')
            except Exception:
                # If releases check fails, just continue without release info
                pass
            
            # Calculate quality score (0-10)
            quality_score = self._calculate_quality_score(
                has_readme, has_license, has_ci_cd, has_releases,
                has_examples, has_docs, has_contributing, has_security_policy,
                release_count
            )
            
            return {
                'has_readme': has_readme,
                'has_license': has_license,
                'has_ci_cd': has_ci_cd,
                'has_releases': has_releases,
                'release_count': release_count,
                'latest_release_date': latest_release_date[:10] if latest_release_date else None,
                'has_examples': has_examples,
                'has_docs': has_docs,
                'has_contributing': has_contributing,
                'has_security_policy': has_security_policy,
                'quality_score': quality_score,
                'details': {
                    'readme': has_readme,
                    'license': has_license,
                    'ci_cd': has_ci_cd,
                    'releases': has_releases,
                    'examples': has_examples,
                    'docs': has_docs,
                    'contributing': has_contributing,
                    'security': has_security_policy
                },
                'error': None  # Explicitly set to None for successful checks
            }
            
        except requests.Timeout:
            result = self._empty_quality_result()
            result['error'] = 'GitHub API timeout'
            return result
        except requests.HTTPError as e:
            result = self._empty_quality_result()
            if e.response.status_code == 403:
                result['error'] = 'GitHub API rate limit exceeded'
            elif e.response.status_code == 404:
                result['error'] = 'Repository contents not accessible'
            else:
                result['error'] = f'GitHub API error: {e.response.status_code}'
            return result
        except Exception as e:
            result = self._empty_quality_result()
            result['error'] = f'Unexpected error: {str(e)}'
            return result
    
    def _calculate_quality_score(
        self,
        has_readme: bool,
        has_license: bool,
        has_ci_cd: bool,
        has_releases: bool,
        has_examples: bool,
        has_docs: bool,
        has_contributing: bool,
        has_security_policy: bool,
        release_count: int
    ) -> float:
        """
        Calculate quality score (0-10)
        
        Scoring:
        - README: 1.5 points (essential)
        - License: 1.0 point (important)
        - CI/CD: 1.5 points (automation)
        - Releases: 1.5 points (versioning)
        - Examples: 1.0 point (usability)
        - Docs: 1.0 point (documentation)
        - Contributing: 0.5 points (community)
        - Security: 0.5 points (security)
        - Release count bonus: up to 1.5 points
        """
        score = 0.0
        
        if has_readme:
            score += 1.5
        if has_license:
            score += 1.0
        if has_ci_cd:
            score += 1.5
        if has_releases:
            score += 1.5
        if has_examples:
            score += 1.0
        if has_docs:
            score += 1.0
        if has_contributing:
            score += 0.5
        if has_security_policy:
            score += 0.5
        
        # Release count bonus
        if release_count >= 20:
            score += 1.5
        elif release_count >= 10:
            score += 1.0
        elif release_count >= 5:
            score += 0.5
        
        return round(min(score, 10.0), 1)
    
    def _check_repo_quality_partial(self, owner: str, repo: str) -> Dict:
        """
        Check quality indicators that don't require contents endpoint
        (useful for monorepos where root contents may not be accessible)
        """
        result = self._empty_quality_result()
        result['error'] = 'Repository exists but root contents not accessible (monorepo - limited quality checks)'
        
        # We can still check for releases without contents endpoint
        try:
            releases_url = f"{self.api_base}/repos/{owner}/{repo}/releases"
            releases_response = requests.get(releases_url, headers=self.headers, timeout=10)
            
            if releases_response.status_code == 200:
                releases = releases_response.json()
                release_count = len(releases)
                result['has_releases'] = release_count > 0
                result['release_count'] = release_count
                if releases:
                    result['latest_release_date'] = releases[0].get('published_at', '')[:10]
        except Exception:
            pass  # Ignore errors for partial checks - error already set above
        
        # Calculate partial quality score (only releases count)
        quality_score = self._calculate_quality_score(
            False, False, False, result['has_releases'],
            False, False, False, False,
            result['release_count']
        )
        result['quality_score'] = quality_score
        
        return result
    
    def _empty_quality_result(self) -> Dict:
        """Return empty quality result structure"""
        return {
            'has_readme': False,
            'has_license': False,
            'has_ci_cd': False,
            'has_releases': False,
            'release_count': 0,
            'latest_release_date': None,
            'has_examples': False,
            'has_docs': False,
            'has_contributing': False,
            'has_security_policy': False,
            'quality_score': 0.0,
            'details': {},
            'error': None  # Will be set by caller if there's an error
        }


