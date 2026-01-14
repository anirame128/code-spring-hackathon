"""
Registry Checker - Validates MCP servers exist in the official registry
Enhanced with async support

Uses MCP Registry API:
- Direct lookup: /v0.1/servers/{serverName}/versions/{version} (exact server name match)
- Versions list: /v0.1/servers/{serverName}/versions (get all versions)
"""
import requests
import urllib.parse
from typing import Dict

try:
    import aiohttp
    ASYNC_AVAILABLE = True
except ImportError:
    ASYNC_AVAILABLE = False

REGISTRY_BASE_URL = "https://registry.modelcontextprotocol.io/v0"


class RegistryChecker:
    """Check if MCP server exists in registry"""
    
    def __init__(self, base_url: str = REGISTRY_BASE_URL):
        self.base_url = base_url
    
    def check_server(self, server_name: str) -> Dict:
        """
        Get server by exact name from MCP registry
        
        Args:
            server_name: Exact server name (e.g., "ai.smithery/smithery-ai-slack")
        
        Note:
            Requires exact server name match. Use the search endpoint separately
            if you need to find server names by keyword.
        
        Returns:
            {
                'found': bool,
                'name': str,
                'description': str,
                'github_url': str,
                'repository': dict,
                'version': str,
                'error': str (if found=False)
            }
        """
        try:
            # Use exact server name lookup via /v0.1/servers/{serverName}/versions/latest
            # First try to get the latest version directly
            encoded_name = urllib.parse.quote(server_name, safe='')
            detail_url = f"{self.base_url.replace('/v0', '/v0.1')}/servers/{encoded_name}/versions/latest"
            
            response = requests.get(detail_url, timeout=10)
            
            # If latest doesn't work, try getting versions list to find latest
            if response.status_code == 404:
                # Try getting all versions to find the latest
                versions_url = f"{self.base_url.replace('/v0', '/v0.1')}/servers/{encoded_name}/versions"
                versions_response = requests.get(versions_url, timeout=10)
                
                if versions_response.status_code == 200:
                    versions_data = versions_response.json()
                    versions = versions_data.get('versions', [])
                    if versions:
                        # Get the first version (usually latest)
                        latest_version = versions[0].get('version', 'latest')
                        detail_url = f"{self.base_url.replace('/v0', '/v0.1')}/servers/{encoded_name}/versions/{latest_version}"
                        response = requests.get(detail_url, timeout=10)
            
            if response.status_code == 404:
                return {
                    'found': False,
                    'error': f'Server "{server_name}" not found in registry. Use exact server name (e.g., "ai.smithery/smithery-ai-slack")'
                }
            
            response.raise_for_status()
            detail_data = response.json()
            
            # Extract server data from response
            server_data = detail_data.get('server', {})
            if not server_data:
                return {
                    'found': False,
                    'error': 'Invalid server data in registry response'
                }
            
            # Extract repository info
            repository = server_data.get('repository', {})
            repo_url = repository.get('url', '')
            
            # Extract GitHub URL if available
            github_url = None
            if repo_url and 'github.com' in repo_url:
                github_url = repo_url
            elif repository.get('source') == 'github':
                # Try to construct from repository ID if available
                repo_id = repository.get('id', '')
                if repo_id:
                    github_url = f"https://github.com/{repo_id}"
            
            # Get metadata from response
            meta = detail_data.get('_meta', {})
            registry_meta = meta.get('io.modelcontextprotocol.registry/official', {})
            
            result = {
                'found': True,
                'name': server_data.get('name', server_name),
                'description': server_data.get('description', 'No description'),
                'github_url': github_url,
                'repository': repository,
                'version': server_data.get('version', 'Unknown'),
                'is_latest': registry_meta.get('isLatest', False),
                'published_at': registry_meta.get('publishedAt', ''),
                'status': registry_meta.get('status', 'unknown'),
                'server_data': server_data  # Include full data for compliance checking
            }
            
            return result
            
        except requests.Timeout:
            return {
                'found': False,
                'error': 'Registry timeout - try again later'
            }
        except requests.HTTPError as e:
            return {
                'found': False,
                'error': f'Registry HTTP error: {e.response.status_code}'
            }
        except requests.RequestException as e:
            return {
                'found': False,
                'error': f'Registry connection failed: {str(e)}'
            }
        except Exception as e:
            return {
                'found': False,
                'error': f'Unexpected error: {str(e)}'
            }
    
    async def check_server_async(self, server_name: str) -> Dict:
        """
        Async version of check_server
        
        Args:
            server_name: Exact server name
        
        Returns:
            Same as check_server
        """
        if not ASYNC_AVAILABLE:
            # Fallback to sync version
            return self.check_server(server_name)
        
        try:
            # Use exact server name lookup via /v0.1/servers/{serverName}/versions/latest
            encoded_name = urllib.parse.quote(server_name, safe='')
            detail_url = f"{self.base_url.replace('/v0', '/v0.1')}/servers/{encoded_name}/versions/latest"
            
            async with aiohttp.ClientSession() as session:
                async with session.get(detail_url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    # If latest doesn't work, try getting versions list to find latest
                    if response.status == 404:
                        # Try getting all versions to find the latest
                        versions_url = f"{self.base_url.replace('/v0', '/v0.1')}/servers/{encoded_name}/versions"
                        async with session.get(versions_url, timeout=aiohttp.ClientTimeout(total=10)) as versions_response:
                            if versions_response.status == 200:
                                versions_data = await versions_response.json()
                                versions = versions_data.get('versions', [])
                                if versions:
                                    # Get the first version (usually latest)
                                    latest_version = versions[0].get('version', 'latest')
                                    detail_url = f"{self.base_url.replace('/v0', '/v0.1')}/servers/{encoded_name}/versions/{latest_version}"
                                    async with session.get(detail_url, timeout=aiohttp.ClientTimeout(total=10)) as latest_response:
                                        response = latest_response
                    
                    if response.status == 404:
                        return {
                            'found': False,
                            'error': f'Server "{server_name}" not found in registry. Use exact server name (e.g., "ai.smithery/smithery-ai-slack")'
                        }
                    
                    response.raise_for_status()
                    detail_data = await response.json()
                    
                    # Extract server data from response
                    server_data = detail_data.get('server', {})
                    if not server_data:
                        return {
                            'found': False,
                            'error': 'Invalid server data in registry response'
                        }
                    
                    # Extract repository info
                    repository = server_data.get('repository', {})
                    repo_url = repository.get('url', '')
                    
                    # Extract GitHub URL if available
                    github_url = None
                    if repo_url and 'github.com' in repo_url:
                        github_url = repo_url
                    elif repository.get('source') == 'github':
                        repo_id = repository.get('id', '')
                        if repo_id:
                            github_url = f"https://github.com/{repo_id}"
                    
                    # Get metadata from response
                    meta = detail_data.get('_meta', {})
                    registry_meta = meta.get('io.modelcontextprotocol.registry/official', {})
                    
                    result = {
                        'found': True,
                        'name': server_data.get('name', server_name),
                        'description': server_data.get('description', 'No description'),
                        'github_url': github_url,
                        'repository': repository,
                        'version': server_data.get('version', 'Unknown'),
                        'is_latest': registry_meta.get('isLatest', False),
                        'published_at': registry_meta.get('publishedAt', ''),
                        'status': registry_meta.get('status', 'unknown'),
                        'server_data': server_data
                    }
                    
                    return result
        except Exception as e:
            return {
                'found': False,
                'error': f'Async registry check failed: {str(e)}'
            }
    

