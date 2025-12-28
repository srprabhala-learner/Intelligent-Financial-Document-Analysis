"""News and market context integration."""

import os
from typing import List, Dict, Optional
from datetime import datetime, timedelta
import requests
from dataclasses import dataclass


@dataclass
class NewsArticle:
    """A news article."""
    title: str
    description: str
    url: str
    published_at: str
    source: str
    relevance_score: float = 0.0


class NewsIntegrator:
    """Integrate news and market context."""
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        news_api: str = "newsapi"  # newsapi, custom
    ):
        """
        Initialize news integrator.
        
        Args:
            api_key: API key for news service (optional for demo)
            news_api: News API service to use
        """
        self.api_key = api_key or os.getenv("NEWS_API_KEY")
        self.news_api = news_api
    
    def get_company_news(
        self,
        company_name: str,
        ticker: Optional[str] = None,
        days: int = 30,
        max_results: int = 10
    ) -> List[NewsArticle]:
        """
        Get recent news for a company.
        
        Args:
            company_name: Company name
            ticker: Stock ticker (optional)
            days: Number of days to look back
            max_results: Maximum number of results
            
        Returns:
            List of NewsArticle objects
        """
        # For MVP, return mock data or use NewsAPI
        if self.api_key and self.news_api == "newsapi":
            return self._fetch_from_newsapi(company_name, ticker, days, max_results)
        else:
            # Return mock data for demo
            return self._get_mock_news(company_name, ticker, max_results)
    
    def _fetch_from_newsapi(
        self,
        company_name: str,
        ticker: Optional[str],
        days: int,
        max_results: int
    ) -> List[NewsArticle]:
        """Fetch news from NewsAPI."""
        try:
            # Build query
            query = company_name
            if ticker:
                query = f"{company_name} OR {ticker}"
            
            # Calculate date range
            to_date = datetime.now()
            from_date = to_date - timedelta(days=days)
            
            # Make API request
            url = "https://newsapi.org/v2/everything"
            params = {
                "q": query,
                "from": from_date.strftime("%Y-%m-%d"),
                "to": to_date.strftime("%Y-%m-%d"),
                "sortBy": "relevancy",
                "pageSize": max_results,
                "apiKey": self.api_key
            }
            
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            articles = []
            
            for item in data.get("articles", [])[:max_results]:
                article = NewsArticle(
                    title=item.get("title", ""),
                    description=item.get("description", ""),
                    url=item.get("url", ""),
                    published_at=item.get("publishedAt", ""),
                    source=item.get("source", {}).get("name", "Unknown"),
                    relevance_score=0.8  # Could be calculated based on content
                )
                articles.append(article)
            
            return articles
        except Exception as e:
            print(f"Error fetching news: {e}")
            return self._get_mock_news(company_name, ticker, max_results)
    
    def _get_mock_news(
        self,
        company_name: str,
        ticker: Optional[str],
        max_results: int
    ) -> List[NewsArticle]:
        """Get mock news articles for demo."""
        mock_articles = [
            NewsArticle(
                title=f"{company_name} Reports Strong Q4 Earnings",
                description=f"{company_name} announced better-than-expected quarterly results...",
                url="https://example.com/news1",
                published_at=(datetime.now() - timedelta(days=5)).isoformat(),
                source="Financial Times",
                relevance_score=0.9
            ),
            NewsArticle(
                title=f"Regulatory Review of {company_name} Operations",
                description="Regulators are reviewing compliance practices...",
                url="https://example.com/news2",
                published_at=(datetime.now() - timedelta(days=12)).isoformat(),
                source="Reuters",
                relevance_score=0.7
            ),
            NewsArticle(
                title=f"{company_name} Announces New Strategic Initiative",
                description="Company unveils plans for digital transformation...",
                url="https://example.com/news3",
                published_at=(datetime.now() - timedelta(days=20)).isoformat(),
                source="Bloomberg",
                relevance_score=0.6
            )
        ]
        
        return mock_articles[:max_results]
    
    def analyze_risk_changes(
        self,
        news_articles: List[NewsArticle],
        baseline_risks: List[str]
    ) -> Dict:
        """
        Analyze how recent news may change risk profile.
        
        Args:
            news_articles: List of recent news articles
            baseline_risks: List of risks from 10-K
            
        Returns:
            Dictionary with risk analysis
        """
        # Simple analysis - in production, use LLM for deeper analysis
        new_risks = []
        updated_risks = []
        
        for article in news_articles:
            # Check if article mentions risks
            if any(keyword in article.title.lower() for keyword in ['risk', 'litigation', 'regulatory', 'investigation']):
                new_risks.append({
                    'source': article.title,
                    'description': article.description,
                    'url': article.url,
                    'date': article.published_at
                })
        
        return {
            'new_risks': new_risks,
            'updated_risks': updated_risks,
            'total_articles_analyzed': len(news_articles)
        }

