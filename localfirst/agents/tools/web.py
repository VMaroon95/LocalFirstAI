"""Web-related tools for LocalFirst AI agents."""

import httpx
import re
from typing import Dict, Any, List, Optional
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup

from .base import Tool, ToolDefinition, ToolParameter, ToolResult

class WebSearchTool(Tool):
    """Tool for searching the web."""
    
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="web_search",
            description="Search the web using DuckDuckGo",
            parameters=[
                ToolParameter(
                    name="query",
                    type="string",
                    description="Search query",
                    required=True
                ),
                ToolParameter(
                    name="max_results",
                    type="number",
                    description="Maximum number of results to return (default: 5)",
                    default=5
                ),
                ToolParameter(
                    name="region",
                    type="string",
                    description="Region for search (e.g., 'us-en', 'uk-en')",
                    default="us-en"
                )
            ]
        )
    
    async def execute(
        self,
        query: str,
        max_results: int = 5,
        region: str = "us-en"
    ) -> ToolResult:
        """Execute web search using DuckDuckGo."""
        try:
            # Use DuckDuckGo Instant Answer API (simplified)
            async with httpx.AsyncClient(timeout=30) as client:
                # First, get a session token
                response = await client.get("https://html.duckduckgo.com/html/", params={
                    "q": query,
                    "kl": region,
                })
                
                if response.status_code != 200:
                    return ToolResult(
                        success=False,
                        error=f"Search request failed with status {response.status_code}"
                    )
                
                # Parse the HTML to extract search results
                soup = BeautifulSoup(response.text, 'html.parser')
                
                results = []
                result_divs = soup.find_all('div', class_='result')[:max_results]
                
                for div in result_divs:
                    # Extract title
                    title_link = div.find('a', class_='result__a')
                    if not title_link:
                        continue
                    
                    title = title_link.get_text(strip=True)
                    url = title_link.get('href', '')
                    
                    # Extract snippet
                    snippet_div = div.find('div', class_='result__snippet')
                    snippet = snippet_div.get_text(strip=True) if snippet_div else ""
                    
                    # Clean up URL (DuckDuckGo sometimes wraps URLs)
                    if url.startswith('/l/?kh='):
                        # Extract actual URL from DuckDuckGo redirect
                        import urllib.parse
                        parsed = urllib.parse.parse_qs(url)
                        if 'uddg' in parsed:
                            url = urllib.parse.unquote(parsed['uddg'][0])
                    
                    if title and url:
                        results.append({
                            "title": title,
                            "url": url,
                            "snippet": snippet,
                        })
                
                if not results:
                    return ToolResult(
                        success=False,
                        error="No search results found"
                    )
                
                return ToolResult(
                    success=True,
                    data=results,
                    metadata={
                        "query": query,
                        "region": region,
                        "result_count": len(results),
                        "max_results": max_results,
                    }
                )
        
        except httpx.TimeoutException:
            return ToolResult(
                success=False,
                error="Search request timed out"
            )
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Search failed: {e}"
            )

class WebFetchTool(Tool):
    """Tool for fetching web page content."""
    
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="web_fetch",
            description="Fetch and extract content from a web page",
            parameters=[
                ToolParameter(
                    name="url",
                    type="string",
                    description="URL to fetch",
                    required=True
                ),
                ToolParameter(
                    name="extract_text",
                    type="boolean",
                    description="Extract only text content (default: true)",
                    default=True
                ),
                ToolParameter(
                    name="max_size_mb",
                    type="number",
                    description="Maximum content size to fetch in MB (default: 5)",
                    default=5
                ),
                ToolParameter(
                    name="follow_redirects",
                    type="boolean",
                    description="Follow redirects (default: true)",
                    default=True
                )
            ]
        )
    
    async def execute(
        self,
        url: str,
        extract_text: bool = True,
        max_size_mb: float = 5,
        follow_redirects: bool = True
    ) -> ToolResult:
        """Execute web page fetching."""
        try:
            # Validate URL
            parsed_url = urlparse(url)
            if not parsed_url.scheme or not parsed_url.netloc:
                return ToolResult(
                    success=False,
                    error="Invalid URL format"
                )
            
            # Set up headers
            headers = {
                'User-Agent': 'Mozilla/5.0 (compatible; LocalFirstAI/1.0; +https://localfirst.ai)',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'Connection': 'keep-alive',
            }
            
            max_size_bytes = int(max_size_mb * 1024 * 1024)
            
            async with httpx.AsyncClient(
                timeout=30,
                follow_redirects=follow_redirects,
                headers=headers
            ) as client:
                
                async with client.stream('GET', url) as response:
                    if response.status_code != 200:
                        return ToolResult(
                            success=False,
                            error=f"HTTP {response.status_code}: {response.reason_phrase}"
                        )
                    
                    # Check content type
                    content_type = response.headers.get('content-type', '').lower()
                    if not any(ct in content_type for ct in ['text/html', 'text/plain', 'application/xml']):
                        return ToolResult(
                            success=False,
                            error=f"Unsupported content type: {content_type}"
                        )
                    
                    # Read content with size limit
                    content = b""
                    async for chunk in response.aiter_bytes():
                        content += chunk
                        if len(content) > max_size_bytes:
                            return ToolResult(
                                success=False,
                                error=f"Content too large (>{max_size_mb}MB)"
                            )
                    
                    # Decode content
                    try:
                        text_content = content.decode('utf-8', errors='replace')
                    except UnicodeDecodeError:
                        text_content = content.decode('latin-1', errors='replace')
                    
                    if extract_text:
                        # Extract text using BeautifulSoup
                        soup = BeautifulSoup(text_content, 'html.parser')
                        
                        # Remove script and style elements
                        for script in soup(["script", "style", "noscript"]):
                            script.decompose()
                        
                        # Get page title
                        title = soup.find('title')
                        title_text = title.get_text(strip=True) if title else ""
                        
                        # Extract main content
                        # Try to find main content areas first
                        main_content = (
                            soup.find('main') or
                            soup.find('article') or
                            soup.find('div', {'id': 'content'}) or
                            soup.find('div', {'class': 'content'}) or
                            soup.find('body')
                        )
                        
                        if main_content:
                            # Get text and clean it up
                            text = main_content.get_text(separator='\n', strip=True)
                            # Remove excessive whitespace
                            text = re.sub(r'\n\s*\n', '\n\n', text)
                            text = re.sub(r'[ \t]+', ' ', text)
                        else:
                            text = soup.get_text(separator='\n', strip=True)
                        
                        # Extract links
                        links = []
                        for link in soup.find_all('a', href=True):
                            href = link['href']
                            link_text = link.get_text(strip=True)
                            if href and link_text:
                                # Make relative URLs absolute
                                absolute_url = urljoin(url, href)
                                links.append({
                                    "text": link_text,
                                    "url": absolute_url
                                })
                        
                        return ToolResult(
                            success=True,
                            data={
                                "title": title_text,
                                "content": text,
                                "links": links[:20],  # Limit to first 20 links
                                "url": str(response.url),  # Final URL after redirects
                            },
                            metadata={
                                "original_url": url,
                                "final_url": str(response.url),
                                "status_code": response.status_code,
                                "content_type": content_type,
                                "content_length": len(content),
                                "text_length": len(text),
                                "link_count": len(links),
                            }
                        )
                    
                    else:
                        # Return raw HTML
                        return ToolResult(
                            success=True,
                            data=text_content,
                            metadata={
                                "url": str(response.url),
                                "status_code": response.status_code,
                                "content_type": content_type,
                                "content_length": len(content),
                            }
                        )
        
        except httpx.TimeoutException:
            return ToolResult(
                success=False,
                error="Request timed out"
            )
        except httpx.ConnectError:
            return ToolResult(
                success=False,
                error="Could not connect to the server"
            )
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Failed to fetch URL: {e}"
            )