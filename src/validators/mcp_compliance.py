"""
MCP Protocol Compliance Checker
Validates that servers comply with MCP protocol specifications
"""
from typing import Dict, List, Optional
import os
import json
import re
import requests
import base64

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv not installed, skip


class MCPComplianceChecker:
    """Check MCP protocol compliance"""
    
    # MCP protocol version (from specification)
    MCP_PROTOCOL_VERSION = "2025-11-25"
    
    # Required server schema fields
    REQUIRED_SERVER_FIELDS = ['name', 'version']
    
    # Valid transport types
    VALID_TRANSPORTS = ['stdio', 'sse', 'streamable-http', 'http']
    
    def __init__(self):
        """Initialize with GitHub token support for rate limit bypass"""
        self.github_headers = {'Accept': 'application/vnd.github.v3+json'}
        
        # Add GitHub Personal Access Token if available (increases rate limit from 60 to 5000/hour)
        github_token = os.getenv('GITHUB_TOKEN') or os.getenv('GITHUB_PAT')
        if github_token:
            self.github_headers['Authorization'] = f'token {github_token}'
    
    def check_compliance(self, server_data: Dict, github_url: Optional[str] = None) -> Dict:
        """
        Check MCP protocol compliance
        
        Args:
            server_data: Server data from registry
        
        Returns:
            {
                'compliant': bool,
                'score': float (0-1.0),
                'issues': List[str],
                'capabilities': {
                    'tools': int,
                    'resources': int,
                    'prompts': int
                },
                'transport': str,
                'protocol_version': str
            }
        """
        issues = []
        score = 1.0
        capabilities = {'tools': 0, 'resources': 0, 'prompts': 0}
        
        # Check required fields
        for field in self.REQUIRED_SERVER_FIELDS:
            if field not in server_data:
                issues.append(f"Missing required field: {field}")
                score -= 0.2
        
        # Check for capabilities (tools, resources, prompts)
        # Try multiple locations in the data structure
        # 1. Direct in server_data
        if 'tools' in server_data:
            tools = server_data.get('tools', [])
            capabilities['tools'] = len(tools) if isinstance(tools, list) else 0
        
        if 'resources' in server_data:
            resources = server_data.get('resources', [])
            capabilities['resources'] = len(resources) if isinstance(resources, list) else 0
        
        if 'prompts' in server_data:
            prompts = server_data.get('prompts', [])
            capabilities['prompts'] = len(prompts) if isinstance(prompts, list) else 0
        
        # 2. In capabilities object
        if 'capabilities' in server_data:
            caps = server_data.get('capabilities', {})
            if isinstance(caps, dict):
                if 'tools' in caps:
                    tools = caps.get('tools', [])
                    capabilities['tools'] = len(tools) if isinstance(tools, list) else capabilities['tools']
                if 'resources' in caps:
                    resources = caps.get('resources', [])
                    capabilities['resources'] = len(resources) if isinstance(resources, list) else capabilities['resources']
                if 'prompts' in caps:
                    prompts = caps.get('prompts', [])
                    capabilities['prompts'] = len(prompts) if isinstance(prompts, list) else capabilities['prompts']
        
        # 3. In nested configs
        for config_key in ['mcpConfig', 'config', 'serverConfig', 'definition', 'serverDefinition']:
            config = server_data.get(config_key, {})
            if isinstance(config, dict):
                if 'tools' in config:
                    tools = config.get('tools', [])
                    if isinstance(tools, list) and capabilities['tools'] == 0:
                        capabilities['tools'] = len(tools)
                if 'resources' in config:
                    resources = config.get('resources', [])
                    if isinstance(resources, list) and capabilities['resources'] == 0:
                        capabilities['resources'] = len(resources)
                if 'prompts' in config:
                    prompts = config.get('prompts', [])
                    if isinstance(prompts, list) and capabilities['prompts'] == 0:
                        capabilities['prompts'] = len(prompts)
                if 'capabilities' in config:
                    caps = config.get('capabilities', {})
                    if isinstance(caps, dict):
                        if 'tools' in caps and capabilities['tools'] == 0:
                            tools = caps.get('tools', [])
                            capabilities['tools'] = len(tools) if isinstance(tools, list) else 0
                        if 'resources' in caps and capabilities['resources'] == 0:
                            resources = caps.get('resources', [])
                            capabilities['resources'] = len(resources) if isinstance(resources, list) else 0
                        if 'prompts' in caps and capabilities['prompts'] == 0:
                            prompts = caps.get('prompts', [])
                            capabilities['prompts'] = len(prompts) if isinstance(prompts, list) else 0
        
        # If capabilities are all 0, try to fetch from GitHub config files
        if sum(capabilities.values()) == 0 and github_url:
            github_caps = self._fetch_capabilities_from_github(github_url)
            if github_caps:
                # Use GitHub capabilities if found
                capabilities = github_caps
        
        # Check transport type - try to fetch from GitHub if not in server_data
        transport = self._extract_transport(server_data)
        if not transport and github_url:
            # Try to fetch transport from server config file in repository
            transport = self._fetch_transport_from_github(github_url)
        
        # If still no transport found, default to stdio (most common for MCP servers)
        # This is a reasonable assumption since stdio is the default transport
        if not transport:
            transport = 'stdio'  # Default assumption for compliant servers
        
        if transport and transport not in self.VALID_TRANSPORTS:
            issues.append(f"Invalid transport type: {transport}")
            score -= 0.1
        
        # Check protocol version compatibility
        # Protocol version is typically in the $schema URL, not in a version field
        # Example: https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json
        version = None
        schema_url = server_data.get('$schema', '')
        if schema_url and 'modelcontextprotocol.io/schemas' in schema_url:
            # Extract version from schema URL (format: .../schemas/YYYY-MM-DD/...)
            match = re.search(r'/schemas/(\d{4}-\d{2}-\d{2})/', schema_url)
            if match:
                version = match.group(1)
        
        # Also check explicit protocol version fields (if present)
        if not version:
            version = (
                server_data.get('protocolVersion') or 
                server_data.get('mcpVersion') or
                server_data.get('protocol_version') or
                server_data.get('mcp_version')
            )
        
        # Check in nested configs
        if not version:
            for config_key in ['mcpConfig', 'config', 'serverConfig', 'definition', 'serverDefinition', 'mcp', 'server']:
                config = server_data.get(config_key, {})
                if isinstance(config, dict):
                    # Check schema URL in nested config
                    nested_schema = config.get('$schema', '')
                    if nested_schema and 'modelcontextprotocol.io/schemas' in nested_schema:
                        match = re.search(r'/schemas/(\d{4}-\d{2}-\d{2})/', nested_schema)
                        if match:
                            version = match.group(1)
                            break
                    # Check explicit version fields
                    version = (
                        config.get('protocolVersion') or 
                        config.get('mcpVersion') or
                        config.get('protocol_version') or
                        config.get('mcp_version')
                    )
                    if version:
                        break
        
        if version:
            # Basic version check (could be enhanced)
            if not self._is_valid_protocol_version(version):
                issues.append(f"Unsupported protocol version: {version}")
                score -= 0.1
        
        # Check for proper schema (already used for protocol version extraction above)
        # This validation is now redundant but kept for explicit schema validation
        if schema_url and 'modelcontextprotocol.io/schemas' not in schema_url:
            issues.append("Schema URL doesn't match MCP specification")
            score -= 0.1
        
        # Ensure score doesn't go below 0
        score = max(0.0, score)
        
        return {
            'compliant': len(issues) == 0,
            'score': round(score, 2),
            'issues': issues,
            'capabilities': capabilities,
            'transport': transport or 'stdio',  # Default to stdio if not found
            'protocol_version': version or 'unknown'
        }
    
    def _extract_transport(self, server_data: Dict) -> Optional[str]:
        """Extract transport type from server data - check multiple possible locations"""
        if not server_data or not isinstance(server_data, dict):
            return None
        
        # Try multiple possible locations in the data structure
        # 1. Direct transport.type
        if isinstance(server_data.get('transport'), dict):
            transport = server_data.get('transport', {}).get('type')
            if transport:
                return str(transport)
        
        # 2. Transport as string
        if isinstance(server_data.get('transport'), str):
            return server_data.get('transport')
        
        # 3. Check in mcpConfig or config
        for config_key in ['mcpConfig', 'config', 'serverConfig', 'mcp']:
            config = server_data.get(config_key, {})
            if isinstance(config, dict):
                if isinstance(config.get('transport'), dict):
                    transport = config.get('transport', {}).get('type')
                    if transport:
                        return str(transport)
                elif isinstance(config.get('transport'), str):
                    return config.get('transport')
        
        # 4. Check in definition or serverDefinition
        for def_key in ['definition', 'serverDefinition', 'server']:
            definition = server_data.get(def_key, {})
            if isinstance(definition, dict):
                if isinstance(definition.get('transport'), dict):
                    transport = definition.get('transport', {}).get('type')
                    if transport:
                        return str(transport)
                elif isinstance(definition.get('transport'), str):
                    return definition.get('transport')
        
        # 5. Check top-level keys that might indicate transport
        # Some registries might store this differently
        for key in ['transportType', 'transport_type', 'connectionType', 'connection_type']:
            if key in server_data:
                value = server_data.get(key)
                if value:
                    return str(value)
        
        return None
    
    def _fetch_transport_from_github(self, github_url: str) -> Optional[str]:
        """
        Fetch transport type from server configuration file in GitHub repository
        
        Args:
            github_url: Full GitHub URL (e.g., "https://github.com/owner/repo")
        
        Returns:
            Transport type string or None if not found
        """
        if not github_url:
            return None
        
        try:
            # Parse GitHub URL
            owner, repo = self._parse_github_url(github_url)
            if not owner or not repo:
                return None
            
            # Common MCP server config file names and locations
            # Try root directory first, then common subdirectories
            # Note: Many MCP servers use stdio by default and don't explicitly define transport
            config_paths = [
                'package.json',  # Check package.json first as many servers use it
                'mcp.json',
                'mcp.config.json', 
                'server.json',
                '.mcp.json',
                'src/mcp.json',
                'src/server.json',
                'config/mcp.json',
                'config/server.json',
                'tsconfig.json',  # Sometimes config is in TypeScript config
            ]
            
            # Try to fetch each config file
            for config_file in config_paths:
                try:
                    # GitHub API: Get file contents
                    api_url = f"https://api.github.com/repos/{owner}/{repo}/contents/{config_file}"
                    response = requests.get(
                        api_url,
                        headers=self.github_headers,
                        timeout=5
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        # Handle both file and array responses (for directories)
                        if isinstance(data, list):
                            # If it's a directory listing, skip
                            continue
                        
                        if data.get('type') == 'file' and data.get('encoding') == 'base64':
                            # Decode base64 content (GitHub API may include newlines)
                            content_b64 = data.get('content', '').replace('\n', '')
                            try:
                                content = base64.b64decode(content_b64).decode('utf-8')
                                config = json.loads(content)
                                
                                # For package.json, check mcp field first
                                if config_file == 'package.json':
                                    # Check various possible locations in package.json
                                    mcp_config = config.get('mcp') or config.get('mcpConfig') or config.get('mcpServer') or config.get('server')
                                    if mcp_config and isinstance(mcp_config, dict):
                                        transport = self._extract_transport(mcp_config)
                                        if transport:
                                            return transport
                                    # Also check if transport is at root level in package.json
                                    transport = self._extract_transport(config)
                                    if transport:
                                        return transport
                                    # Check bin field - if it exists, likely stdio
                                    if config.get('bin'):
                                        # Most MCP servers with bin field use stdio
                                        return 'stdio'
                                else:
                                    # Extract transport from config
                                    transport = self._extract_transport(config)
                                    if transport:
                                        return transport
                                    # If config has a main/bin entry, likely stdio
                                    if config.get('main') or config.get('bin'):
                                        return 'stdio'
                            except (json.JSONDecodeError, UnicodeDecodeError, Exception):
                                continue
                except (requests.RequestException, Exception):
                    continue
            
        except Exception:
            pass
        
        return None
    
    def _parse_github_url(self, url: str) -> tuple:
        """Extract owner and repo from GitHub URL"""
        if not url:
            return (None, None)
        
        url = url.strip()
        if url.startswith('git+'):
            url = url[4:]
        if url.endswith('.git'):
            url = url[:-4]
        if not url.startswith('http'):
            url = f"https://{url}"
        
        try:
            if 'github.com' in url:
                parts = url.split('github.com/')[-1].split('/')
                if len(parts) >= 2:
                    return (parts[0], parts[1])
        except:
            pass
        
        return (None, None)
    
    def _fetch_capabilities_from_github(self, github_url: str) -> Optional[Dict]:
        """
        Fetch capabilities (tools, resources, prompts) from server configuration file in GitHub repository
        
        Args:
            github_url: Full GitHub URL (e.g., "https://github.com/owner/repo")
        
        Returns:
            Dict with tools, resources, prompts counts or None if not found
        """
        if not github_url:
            return None
        
        try:
            # Parse GitHub URL
            owner, repo = self._parse_github_url(github_url)
            if not owner or not repo:
                return None
            
            # Common MCP server config file names
            # server.json is a common MCP server configuration file (like exa-mcp-server uses)
            config_paths = [
                'server.json',  # Check server.json first - common MCP config
                'package.json',
                'mcp.json',
                'mcp.config.json', 
                '.mcp.json',
                'src/mcp.json',
                'src/server.json',
            ]
            
            # Try to fetch each config file
            for config_file in config_paths:
                try:
                    # GitHub API: Get file contents
                    api_url = f"https://api.github.com/repos/{owner}/{repo}/contents/{config_file}"
                    response = requests.get(
                        api_url,
                        headers=self.github_headers,
                        timeout=5
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        if isinstance(data, list):
                            continue
                        
                        if data.get('type') == 'file' and data.get('encoding') == 'base64':
                            # Decode base64 content
                            content_b64 = data.get('content', '').replace('\n', '')
                            try:
                                content = base64.b64decode(content_b64).decode('utf-8')
                                config = json.loads(content)
                                
                                # For package.json, check mcp field
                                if config_file == 'package.json':
                                    mcp_config = config.get('mcp') or config.get('mcpConfig') or config.get('mcpServer')
                                    if mcp_config and isinstance(mcp_config, dict):
                                        config = mcp_config
                                
                                # Extract capabilities from config
                                caps = {'tools': 0, 'resources': 0, 'prompts': 0}
                                
                                # Check for tools, resources, prompts
                                if 'tools' in config:
                                    tools = config.get('tools', [])
                                    caps['tools'] = len(tools) if isinstance(tools, list) else 0
                                
                                if 'resources' in config:
                                    resources = config.get('resources', [])
                                    caps['resources'] = len(resources) if isinstance(resources, list) else 0
                                
                                if 'prompts' in config:
                                    prompts = config.get('prompts', [])
                                    caps['prompts'] = len(prompts) if isinstance(prompts, list) else 0
                                
                                # Check in capabilities object
                                if 'capabilities' in config:
                                    capabilities_obj = config.get('capabilities', {})
                                    if isinstance(capabilities_obj, dict):
                                        if 'tools' in capabilities_obj:
                                            tools = capabilities_obj.get('tools', [])
                                            caps['tools'] = len(tools) if isinstance(tools, list) else caps['tools']
                                        if 'resources' in capabilities_obj:
                                            resources = capabilities_obj.get('resources', [])
                                            caps['resources'] = len(resources) if isinstance(resources, list) else caps['resources']
                                        if 'prompts' in capabilities_obj:
                                            prompts = capabilities_obj.get('prompts', [])
                                            caps['prompts'] = len(prompts) if isinstance(prompts, list) else caps['prompts']
                                
                                # Return if we found any capabilities
                                if sum(caps.values()) > 0:
                                    return caps
                            except (json.JSONDecodeError, UnicodeDecodeError, Exception):
                                continue
                except (requests.RequestException, Exception):
                    continue
            
        except Exception:
            pass
        
        # If no capabilities found in config files, try to parse source files
        # Many MCP servers define tools in TypeScript/JavaScript source code
        source_caps = self._parse_capabilities_from_source(github_url)
        if source_caps and sum(source_caps.values()) > 0:
            return source_caps
        
        return None
    
    def _parse_capabilities_from_source(self, github_url: str) -> Optional[Dict]:
        """
        Try to parse capabilities from source code files
        Looks for tool/resource/prompt definitions in TypeScript/JavaScript files
        
        Args:
            github_url: Full GitHub URL
        
        Returns:
            Dict with tools, resources, prompts counts or None
        """
        if not github_url:
            return None
        
        try:
            owner, repo = self._parse_github_url(github_url)
            if not owner or not repo:
                return None
            
            # Try to get the main source file or index file
            source_files = [
                'src/index.ts',
                'src/index.js',
                'src/server.ts',
                'src/server.js',
                'index.ts',
                'index.js',
                'server.ts',
                'server.js',
            ]
            
            caps = {'tools': 0, 'resources': 0, 'prompts': 0}
            
            for source_file in source_files:
                try:
                    api_url = f"https://api.github.com/repos/{owner}/{repo}/contents/{source_file}"
                    response = requests.get(
                        api_url,
                        headers=self.github_headers,
                        timeout=5
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        if data.get('type') == 'file' and data.get('encoding') == 'base64':
                            content_b64 = data.get('content', '').replace('\n', '')
                            try:
                                content = base64.b64decode(content_b64).decode('utf-8')
                                
                                # Use regex to find tool/resource/prompt definitions
                                # Pattern 1: tools: [...] or tools = [...]
                                tools_pattern = r'tools\s*[:=]\s*\[([^\]]*)\]'
                                tools_matches = re.findall(tools_pattern, content, re.IGNORECASE | re.DOTALL)
                                if tools_matches:
                                    # Count items in the array (rough estimate)
                                    for match in tools_matches:
                                        # Count object definitions or function calls
                                        # Look for patterns like { name: "...", ... }
                                        object_count = len(re.findall(r'\{[^}]*name\s*:', match))
                                        if object_count > 0:
                                            caps['tools'] = max(caps['tools'], object_count)
                                        else:
                                            # Fallback: count commas + 1
                                            items = [item.strip() for item in match.split(',') if item.strip() and item.strip() != '...']
                                            caps['tools'] = max(caps['tools'], len(items))
                                
                                # Pattern 2: Look for tool name patterns (web_search_exa, get_code_context_exa, etc.)
                                # These are often exported or defined as const/function
                                tool_name_pattern = r'(?:const|function|export\s+(?:const|function|async\s+function))\s+(\w+_(?:exa|tool|search|code|research|crawl|linkedin|researcher|deep))'
                                tool_names = re.findall(tool_name_pattern, content, re.IGNORECASE)
                                if tool_names:
                                    caps['tools'] = max(caps['tools'], len(set(tool_names)))
                                
                                # Pattern 3: Look for registerTool, listTools, etc. calls
                                tool_function_pattern = r'(?:listTools|registerTool|defineTool|addTool|createTool)\s*[:(]'
                                tool_functions = re.findall(tool_function_pattern, content, re.IGNORECASE)
                                if tool_functions:
                                    caps['tools'] = max(caps['tools'], len(tool_functions))
                                
                                # Similar patterns for resources
                                resources_pattern = r'resources\s*[:=]\s*\[([^\]]*)\]'
                                resources_matches = re.findall(resources_pattern, content, re.IGNORECASE | re.DOTALL)
                                if resources_matches:
                                    for match in resources_matches:
                                        object_count = len(re.findall(r'\{[^}]*name\s*:', match))
                                        if object_count > 0:
                                            caps['resources'] = max(caps['resources'], object_count)
                                        else:
                                            items = [item.strip() for item in match.split(',') if item.strip() and item.strip() != '...']
                                            caps['resources'] = max(caps['resources'], len(items))
                                
                                # Similar patterns for prompts
                                prompts_pattern = r'prompts\s*[:=]\s*\[([^\]]*)\]'
                                prompts_matches = re.findall(prompts_pattern, content, re.IGNORECASE | re.DOTALL)
                                if prompts_matches:
                                    for match in prompts_matches:
                                        object_count = len(re.findall(r'\{[^}]*name\s*:', match))
                                        if object_count > 0:
                                            caps['prompts'] = max(caps['prompts'], object_count)
                                        else:
                                            items = [item.strip() for item in match.split(',') if item.strip() and item.strip() != '...']
                                            caps['prompts'] = max(caps['prompts'], len(items))
                                
                                # If we found any capabilities, return them
                                if sum(caps.values()) > 0:
                                    return caps
                                    
                            except (UnicodeDecodeError, Exception):
                                continue
                except (requests.RequestException, Exception):
                    continue
            
            # If we found some capabilities, return them even if not complete
            if sum(caps.values()) > 0:
                return caps
                
        except Exception:
            pass
        
        return None
    
    def _is_valid_protocol_version(self, version: str) -> bool:
        """Check if protocol version is valid"""
        # Accept versions that match or are compatible with current spec
        # Format: YYYY-MM-DD
        try:
            # Basic validation - could be enhanced
            if len(version) == 10 and version.count('-') == 2:
                return True
            # Also accept semantic versions
            if version.startswith('2024-') or version.startswith('2025-'):
                return True
        except Exception:
            pass
        return False
    
    def get_capability_summary(self, server_data: Dict) -> Dict:
        """
        Extract capability summary from server data
        
        Returns:
            {
                'has_tools': bool,
                'has_resources': bool,
                'has_prompts': bool,
                'capability_count': int
            }
        """
        capabilities = {'tools': 0, 'resources': 0, 'prompts': 0}
        
        # Try to extract from various possible locations
        if 'tools' in server_data:
            tools = server_data.get('tools', [])
            capabilities['tools'] = len(tools) if isinstance(tools, list) else 0
        
        if 'resources' in server_data:
            resources = server_data.get('resources', [])
            capabilities['resources'] = len(resources) if isinstance(resources, list) else 0
        
        if 'prompts' in server_data:
            prompts = server_data.get('prompts', [])
            capabilities['prompts'] = len(prompts) if isinstance(prompts, list) else 0
        
        total = sum(capabilities.values())
        
        return {
            'has_tools': capabilities['tools'] > 0,
            'has_resources': capabilities['resources'] > 0,
            'has_prompts': capabilities['prompts'] > 0,
            'capability_count': total,
            'details': capabilities
        }
