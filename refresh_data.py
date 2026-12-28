#!/usr/bin/env python3
"""
Refresh actor filmography data from TMDb website using Playwright (headless browser).
Bypasses TMDb's 403 anti-scraping by using a real browser.

Usage: python3 refresh_data.py [actor_slug ...]
  No args = refresh all actors in data/actors.json
"""

import json
import re
import sys
import os
import time
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')

# Keywords to exclude (talk shows, documentaries, behind-the-scenes, self appearances)
EXCLUDE_PATTERNS = [
    'made in hollywood', 'cbs fall first look', 'slugfest', 'home invasion',
    'the twilight zone', 'sess\u00e3o de terapia', "here's how it was",
    'browncoats unite', 'done the impossible',
]

# Global browser instance (reused across fetches)
_browser = None
_page = None


def get_page():
    """Get or create the Playwright page instance."""
    global _browser, _page
    if _page is None:
        from playwright.sync_api import sync_playwright
        _pw = sync_playwright().start()
        _browser = _pw.chromium.launch(headless=True)
        _page = _browser.new_page()
        _page.set_default_timeout(30000)
    return _page


def close_browser():
    global _browser, _page, _pw
    if _browser:
        _browser.close()
    if '_pw' in globals() and _pw:
        _pw.stop()
    _browser = None
    _page = None


def fetch_html(url, retries=2):
    """Fetch a URL using Playwright browser."""
    page = get_page()
    for attempt in range(retries):
        try:
            page.goto(url, wait_until='domcontentloaded', timeout=30000)
            time.sleep(1.5)  # Let JS render
            content = page.content()
            if 'Page Not Found' in content and '404' not in url:
                # Might be a real 404 or a redirect issue
                if attempt < retries - 1:
                    time.sleep(2)
                    continue
            return content
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(3 * (attempt + 1))
            else:
                print(f"  ! Failed to fetch {url}: {e}")
                return None
    return None


def extract_credits_from_html(html):
    """Extract movie/TV credits from TMDb person page HTML."""
    credits = []

    row_pattern = re.compile(
        r'<tr[^>]*>\s*<td[^>]*>\s*(\d{4}|\u2014)\s*</td>.*?<a[^>]*href="(/(?:movie|tv)/[^"]+)"[^>]*>\s*([^<]+?)\s*</a>(.*?)</td>',
        re.DOTALL
    )

    for match in row_pattern.finditer(html):
        year_str, path, title, rest = match.groups()

        media_type = 'movie' if path.startswith('/movie/') else 'tv'
        title = title.strip()
        if not title:
            continue

        role_text = re.sub(r'<[^>]+>', ' ', rest)
        role_text = re.sub(r'\s+', ' ', role_text).strip()

        ep_match = re.search(r'(\d+)\s+episodes?', role_text, re.IGNORECASE)
        episode_count = int(ep_match.group(1)) if ep_match else None

        credits.append({
            'year': int(year_str) if year_str.isdigit() else None,
            'title': title,
            'role': role_text[:120],
            'episode_count': episode_count,
            'type': media_type,
            'tmdbPath': path,
        })

    return credits


def should_exclude_credit(credit):
    """Check if a credit should be excluded from the collection."""
    title_lower = credit['title'].lower()
    role_lower = credit['role'].lower()

    for pat in EXCLUDE_PATTERNS:
        if pat.lower() in title_lower:
            return True

    if credit['type'] == 'tv' and credit.get('episode_count') is not None:
        if credit['episode_count'] < 3:
            return True

    if re.search(r'\bas self\b', role_lower) or 'herself' in role_lower:
        return True

    return False


def fetch_detail(url):
    """Fetch a movie/TV detail page and extract poster + overview + genres."""
    html = fetch_html(url)
    if not html:
        return None

    result = {}

    poster_match = re.search(
        r'<img[^>]*src="(https://media\.themoviedb\.org/t/p/[^"]+)"[^>]*>', html)
    if poster_match:
        result['poster'] = poster_match.group(1)
        hash_match = re.search(r'/t/p/[^/]+/([^"?]+)', result['poster'])
        if hash_match:
            result['backdrop'] = f"https://media.themoviedb.org/t/p/w780/{hash_match.group(1)}"

    overview_match = re.search(
        r'<p[^>]*class="[^"]*overview[^"]*"[^>]*>(.*?)</p>', html, re.DOTALL)
    if not overview_match:
        overview_match = re.search(r'"overview"\s*:\s*"([^"]*)"', html)
    if overview_match:
        text = re.sub(r'<[^>]+>', '', overview_match.group(1)).strip()
        text = (text.replace('&amp;', '&').replace('&#39;', "\'")
                    .replace('&quot;', '\\"').replace('&lt;', '<').replace('&gt;', '>'))
        result['overview'] = text

    genres = re.findall(r'<a[^>]*href="/genre/\d+"[^>]*>\s*([^<]+?)\s*</a>', html)
    if genres:
        result['genres'] = genres

    return result if result else None


def refresh_actor(slug, actor_data):
    """Refresh a single actor's data in-place. Returns True on success."""
    person = actor_data.get('person', {})
    tmdb_id = person.get('tmdb_id')
    if not tmdb_id:
        print(f"! No tmdb_id for {slug}, skipping")
        return False

    print(f"\n{'=' * 60}")
    print(f"Refreshing: {person.get('name', slug)} (TMDb ID: {tmdb_id})")
    print(f"{'=' * 60}")

    html = fetch_html(f"https://www.themoviedb.org/person/{tmdb_id}-{slug}")
    if not html or 'Page Not Found' in (html or ''):
        html = fetch_html(f"https://www.themoviedb.org/person/{tmdb_id}")
    if not html or 'Page Not Found' in (html or ''):
        print("! Could not fetch person page")
        return False

    all_credits = extract_credits_from_html(html)
    print(f"  Found {len(all_credits)} credits on TMDb page")

    filtered = [c for c in all_credits if not should_exclude_credit(c)]

    by_path = {}
    for c in filtered:
        existing = by_path.get(c['tmdbPath'])
        if existing is None or (c['year'] or 0) > (existing['year'] or 0):
            by_path[c['tmdbPath']] = c
    filtered = list(by_path.values())
    print(f"  After filtering/dedup: {len(filtered)} "
          f"({sum(1 for c in filtered if c['type'] == 'movie')} movies, "
          f"{sum(1 for c in filtered if c['type'] == 'tv')} TV)")

    existing_paths = set()
    for m in actor_data.get('movies', []):
        existing_paths.add(m.get('tmdbPath', ''))
    for t in actor_data.get('tvShows', []):
        existing_paths.add(t.get('tmdbPath', ''))

    new_credits = [c for c in filtered if c['tmdbPath'] not in existing_paths]
    print(f"  New titles to add: {len(new_credits)}")

    if not new_credits:
        print("  \u2713 Already up to date!")
        actor_data['lastUpdated'] = datetime.now().strftime('%Y-%m-%d')
        return True

    added = 0
    for i, credit in enumerate(new_credits):
        print(f"  [{i + 1}/{len(new_credits)}] {credit['title']} ({credit['year']})...")
        detail = fetch_detail(f"https://www.themoviedb.org{credit['tmdbPath']}")
        time.sleep(1)

        entry = {
            'year': credit['year'],
            'title_en': credit['title'],
            'role': credit['role'],
            'type': credit['type'],
            'tmdbPath': credit['tmdbPath'],
            'poster': (detail or {}).get('poster', ''),
            'backdrop': (detail or {}).get('backdrop', ''),
            'overview': (detail or {}).get('overview', ''),
            'genres': (detail or {}).get('genres', []),
        }

        if credit['type'] == 'movie':
            actor_data['movies'].append(entry)
        else:
            actor_data['tvShows'].append(entry)
        added += 1
        print("    \u2713 Added")

    actor_data['movies'].sort(key=lambda x: x.get('year') or 0, reverse=True)
    actor_data['tvShows'].sort(key=lambda x: x.get('year') or 0, reverse=True)
    actor_data['lastUpdated'] = datetime.now().strftime('%Y-%m-%d')

    print(f"  \u2713 Added {added} new titles. "
          f"Total: {len(actor_data['movies'])} movies + {len(actor_data['tvShows'])} TV")
    return True


def update_actor_index():
    """Rebuild data/actors.json counts from individual actor files."""
    actors_file = os.path.join(DATA_DIR, 'actors.json')
    with open(actors_file, 'r', encoding='utf-8') as f:
        index = json.load(f)

    for actor_entry in index.get('actors', []):
        slug = actor_entry.get('slug')
        data_file = os.path.join(DATA_DIR, f'{slug}.json')
        if not os.path.exists(data_file):
            continue
        with open(data_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        actor_entry['movieCount'] = len(data.get('movies', []))
        actor_entry['tvCount'] = len(data.get('tvShows', []))
        actor_entry['lastUpdated'] = data.get('lastUpdated', '')

    with open(actors_file, 'w', encoding='utf-8') as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    print(f"\n\u2713 Updated data/actors.json")


def main():
    args = sys.argv[1:]

    actors_file = os.path.join(DATA_DIR, 'actors.json')
    with open(actors_file, 'r', encoding='utf-8') as f:
        index = json.load(f)

    all_actors = index.get('actors', [])
    if args:
        targets = [a for a in all_actors if a.get('slug') in args]
        if not targets:
            print(f"No matching actors for: {args}")
            sys.exit(1)
    else:
        targets = all_actors

    print(f"Actors to refresh: {len(targets)}")

    try:
        refreshed = 0
        for actor_entry in targets:
            slug = actor_entry.get('slug')
            if not slug:
                continue
            data_file = os.path.join(DATA_DIR, f'{slug}.json')
            if not os.path.exists(data_file):
                print(f"! Missing data file for {slug}, skipping")
                continue

            with open(data_file, 'r', encoding='utf-8') as f:
                actor_data = json.load(f)

            if refresh_actor(slug, actor_data):
                with open(data_file, 'w', encoding='utf-8') as f:
                    json.dump(actor_data, f, ensure_ascii=False, indent=2)
                refreshed += 1

        update_actor_index()

        print(f"\n{'=' * 60}")
        print(f"Done! Refreshed {refreshed}/{len(targets)} actors")
        print(f"{'=' * 60}")
    finally:
        close_browser()


if __name__ == '__main__':
    main()
