import re
import json
import urllib.parse
import requests
from bs4 import BeautifulSoup

class ContactScraper:
    def __init__(self, user_agent=None, timeout=10):
        # Setting a standard browser User-Agent prevents basic scraper blocking
        self.headers = {
            "User-Agent": user_agent or (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        }
        self.timeout = timeout

        # Compiled Regex Patterns
        self.email_pattern = re.compile(
            r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',
            re.IGNORECASE
        )
        self.phone_pattern = re.compile(
            r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}'
        )

        self.social_domains = [
            "facebook.com", "twitter.com", "x.com", "linkedin.com",
            "instagram.com", "youtube.com", "github.com"
        ]

    def fetch_html(self, url):
        """Fetches HTML content from a URL safely."""
        try:
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()
            return response.text
        except requests.RequestException as e:
            print(f"[!] Warning: Could not fetch {url}: {e}")
            return None

    def extract_emails(self, text, soup):
        """Extracts email addresses from page body text and mailto: links."""
        emails = set(re.findall(self.email_pattern, text))

        # Check explicit mailto: links
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            if href.startswith("mailto:"):
                clean_email = href.replace("mailto:", "").split("?")[0].strip()
                if clean_email:
                    emails.add(clean_email)

        return emails

    def extract_phones(self, text, soup):
        """Extracts phone numbers from page body text and tel: links."""
        phones = set()

        # Check explicit tel: links (most reliable source)
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            if href.startswith("tel:"):
                clean_phone = href.replace("tel:", "").strip()
                if clean_phone:
                    phones.add(clean_phone)

        # Match text patterns and filter by standard digit length (7 to 15 digits)
        raw_matches = re.findall(self.phone_pattern, text)
        for match in raw_matches:
            digits_only = re.sub(r'\D', '', match)
            if 7 <= len(digits_only) <= 15:
                phones.add(match.strip())

        return phones

    def extract_socials(self, soup):
        """Extracts social media profile links found on the page."""
        socials = set()
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            if any(domain in href.lower() for domain in self.social_domains):
                socials.add(href)
        return socials

    def find_contact_pages(self, soup, base_url):
        """Identifies links pointing to 'Contact Us', 'About', or 'Reach Us' pages."""
        contact_keywords = ["contact", "about", "reach", "get-in-touch", "location"]
        contact_links = set()

        base_domain = urllib.parse.urlparse(base_url).netloc

        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            text = anchor.get_text().lower()

            if any(kw in href.lower() or kw in text for kw in contact_keywords):
                full_url = urllib.parse.urljoin(base_url, href)
                # Ensure the link stays within the target domain
                if urllib.parse.urlparse(full_url).netloc == base_domain:
                    contact_links.add(full_url)

        return list(contact_links)

    def scrape(self, target_url, crawl_contact_pages=True):
        """Scrapes target website and aggregates contact info."""
        print(f"[*] Scraping root domain: {target_url}")
        html = self.fetch_html(target_url)
        if not html:
            return None

        soup = BeautifulSoup(html, "html.parser")

        emails = self.extract_emails(html, soup)
        phones = self.extract_phones(html, soup)
        socials = self.extract_socials(soup)
        contact_pages = self.find_contact_pages(soup, target_url)

        # Crawl discovered contact sub-pages if requested
        if crawl_contact_pages:
            for page in contact_pages:
                if page == target_url:
                    continue
                print(f"[*] Crawling contact page: {page}")
                sub_html = self.fetch_html(page)
                if sub_html:
                    sub_soup = BeautifulSoup(sub_html, "html.parser")
                    emails.update(self.extract_emails(sub_html, sub_soup))
                    phones.update(self.extract_phones(sub_html, sub_soup))
                    socials.update(self.extract_socials(sub_soup))

        return {
            "target_url": target_url,
            "emails": sorted(list(emails)),
            "phones": sorted(list(phones)),
            "social_links": sorted(list(socials)),
            "contact_pages_scraped": contact_pages
        }


# --- Example Usage ---
if __name__ == "__main__":
    scraper = ContactScraper()

    target = "https://example.com"  # Replace with target domain
    results = scraper.scrape(target, crawl_contact_pages=True)

    if results:
        print("\n--- Scraping Results ---")
        print(json.dumps(results, indent=2))
