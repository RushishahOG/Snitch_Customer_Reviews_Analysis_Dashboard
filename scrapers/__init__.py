"""Scraper package for SNITCH customer reviews."""

from scrapers.mouthshut_scraper import MouthShutScraper
from scrapers.trustpilot_scraper import TrustpilotScraper

__all__ = ["TrustpilotScraper", "MouthShutScraper"]
